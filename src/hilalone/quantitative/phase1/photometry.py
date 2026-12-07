"""Mesin perhitungan Phase 1 — Photometric Analysis (CPU-only, float64 presisi tinggi).

Seluruh perhitungan bekerja secara read-only terhadap snapshot citra dan ROI tanpa pernah
mengubah citra ilmiah sumber atau berkas asli.
"""

from __future__ import annotations

import math
import time
from typing import Sequence

import numpy as np

from hilalone.quantitative.data_source import (
    QuantitativeSourceSnapshot,
    extract_analysis_plane,
)
from hilalone.quantitative.phase1.models import (
    FORMULA_DOCS,
    BackgroundEstimator,
    HistogramBinData,
    MeasurementStatus,
    MetricValue,
    MultiBackgroundMode,
    NoiseEstimator,
    PhotometricConfig,
    PhotometricResult,
    RegionStatistics,
)
from hilalone.quantitative.roi import RoiRegion, detect_roi_overlap

_MAD_SCALE = 1.4826
_MEDIAN_VARIANCE_FACTOR = math.pi / 2.0
_ZERO_EPS = 1e-12


def compute_mad_sigma(values: np.ndarray) -> float:
    """Menghitung simpangan baku robust berbasis MAD: ``1.4826 * median(|x - median(x)|)``."""
    arr = np.asarray(values, dtype=np.float64)
    if arr.size == 0:
        return 0.0
    med = float(np.median(arr))
    mad = float(np.median(np.abs(arr - med)))
    return float(_MAD_SCALE * mad)


def apply_sigma_clipping(
    values: np.ndarray,
    *,
    sigma: float = 3.0,
    max_iters: int = 5,
) -> tuple[np.ndarray, int]:
    """Melakukan iterasi sigma clipping robust berbasis median + MAD/STD.

    Mengembalikan ``(nilai_tersisa, jumlah_piksel_tertolak)``.
    """
    arr = np.asarray(values, dtype=np.float64).ravel()
    if arr.size < 3 or sigma <= 0 or max_iters <= 0:
        return arr, 0

    keep = np.ones(arr.size, dtype=bool)
    for _ in range(max_iters):
        cur = arr[keep]
        if cur.size < 3:
            break
        center = float(np.median(cur))
        spread = compute_mad_sigma(cur)
        if spread <= _ZERO_EPS:
            # Fallback ke std bila >50% piksel identik sehingga MAD = 0 tetapi ada outlier jelas
            spread = float(np.std(cur, ddof=1)) if cur.size > 1 else 0.0
        if spread <= _ZERO_EPS:
            break
        lo = center - sigma * spread
        hi = center + sigma * spread
        new_keep = keep & (arr >= lo) & (arr <= hi)
        if int(np.count_nonzero(new_keep)) == int(np.count_nonzero(keep)):
            break
        if int(np.count_nonzero(new_keep)) < 2:
            break
        keep = new_keep

    kept = arr[keep]
    rejected = int(arr.size - kept.size)
    return kept, rejected


def _infer_saturation_threshold(snapshot: QuantitativeSourceSnapshot) -> tuple[float | None, bool]:
    """Menentukan ambang saturasi: eksplisit dari kalibrasi/FITS atau bawaan tipe integer."""
    if snapshot.calibration.saturation_level is not None and snapshot.calibration.saturation_level > 0:
        return float(snapshot.calibration.saturation_level), True
    dt = snapshot.data.dtype
    if dt == np.uint8:
        return 255.0, False
    if dt == np.uint16:
        return 65535.0, False
    return None, False


def compute_region_statistics(
    values: np.ndarray,
    *,
    region_id: str,
    label: str,
    saturation_threshold: float | None = None,
    sigma_clip: bool = False,
    sigma_clip_sigma: float = 3.0,
    sigma_clip_max_iters: int = 5,
    touches_border: bool = False,
    out_of_bounds: bool = False,
) -> tuple[RegionStatistics, np.ndarray]:
    """Menghitung statistik intensitas lengkap untuk vektor piksel suatu ROI.

    Mengembalikan ``(RegionStatistics, used_finite_values)``.
    """
    raw = np.asarray(values, dtype=np.float64).ravel()
    total_px = int(raw.size)
    finite_mask = np.isfinite(raw)
    valid = raw[finite_mask]
    valid_px = int(valid.size)
    invalid_px = int(total_px - valid_px)

    if valid_px == 0:
        stats = RegionStatistics(
            region_id=region_id,
            label=label,
            total_pixels=total_px,
            valid_pixels=0,
            invalid_pixels=invalid_px,
            clipped_pixels=0,
            used_pixels=0,
            saturated_pixels=0,
            saturation_threshold=saturation_threshold,
            mean=None,
            median=None,
            std=None,
            robust_sigma_mad=None,
            minimum=None,
            maximum=None,
            p5=None,
            p25=None,
            p75=None,
            p95=None,
            integrated_intensity=None,
            touches_border=touches_border,
            out_of_bounds=out_of_bounds,
        )
        return stats, valid

    sat_px = (
        int(np.count_nonzero(valid >= (saturation_threshold - 1e-6)))
        if saturation_threshold is not None
        else 0
    )

    clipped_px = 0
    used = valid
    if sigma_clip and valid.size >= 3:
        used, clipped_px = apply_sigma_clipping(
            valid,
            sigma=sigma_clip_sigma,
            max_iters=sigma_clip_max_iters,
        )

    p5, p25, med, p75, p95 = np.percentile(used, [5.0, 25.0, 50.0, 75.0, 95.0])
    std_val = float(np.std(used, ddof=1)) if used.size > 1 else 0.0
    mad_sigma = compute_mad_sigma(used)

    stats = RegionStatistics(
        region_id=region_id,
        label=label,
        total_pixels=total_px,
        valid_pixels=valid_px,
        invalid_pixels=invalid_px,
        clipped_pixels=clipped_px,
        used_pixels=int(used.size),
        saturated_pixels=sat_px,
        saturation_threshold=saturation_threshold,
        mean=float(np.mean(used)),
        median=float(med),
        std=std_val,
        robust_sigma_mad=mad_sigma,
        minimum=float(np.min(used)),
        maximum=float(np.max(used)),
        p5=float(p5),
        p25=float(p25),
        p75=float(p75),
        p95=float(p95),
        integrated_intensity=float(np.sum(used)),
        touches_border=touches_border,
        out_of_bounds=out_of_bounds,
    )
    return stats, used


def _build_histogram(
    signal_vals: np.ndarray,
    bg_vals: np.ndarray,
    bins: int,
) -> HistogramBinData | None:
    if signal_vals.size == 0 and bg_vals.size == 0:
        return None
    parts = [arr for arr in (signal_vals, bg_vals) if arr.size > 0]
    all_v = np.concatenate(parts)
    vmin = float(np.min(all_v))
    vmax = float(np.max(all_v))
    n_bins = max(8, min(256, int(bins)))
    if abs(vmax - vmin) <= _ZERO_EPS:
        vmin -= 0.5
        vmax += 0.5
    edges = np.linspace(vmin, vmax, n_bins + 1, dtype=np.float64)
    sig_cnt, _ = np.histogram(signal_vals, bins=edges)
    bg_cnt, _ = np.histogram(bg_vals, bins=edges)
    width = max(_ZERO_EPS, float(edges[1] - edges[0]))
    sig_den = sig_cnt / (max(1, signal_vals.size) * width) if signal_vals.size > 0 else np.zeros(n_bins)
    bg_den = bg_cnt / (max(1, bg_vals.size) * width) if bg_vals.size > 0 else np.zeros(n_bins)
    return HistogramBinData(
        bin_edges=tuple(float(v) for v in edges),
        signal_counts=tuple(int(v) for v in sig_cnt),
        background_counts=tuple(int(v) for v in bg_cnt),
        signal_density=tuple(float(v) for v in sig_den),
        background_density=tuple(float(v) for v in bg_den),
    )


def _compute_integrated_snr(
    *,
    snapshot: QuantitativeSourceSnapshot,
    signal_values: np.ndarray,
    signal_mask_full: np.ndarray,
    bg_mask_full: np.ndarray,
    bg_level: float,
    bg_noise: float,
    n_bg: int,
    bg_estimator: BackgroundEstimator,
) -> MetricValue:
    """Menghitung Integrated Photometric SNR HANYA jika variance map atau gain+read_noise valid."""
    if not snapshot.is_linear or snapshot.is_display_processed:
        return MetricValue(
            name="Integrated Photometric SNR",
            value=None,
            status=MeasurementStatus.NOT_AVAILABLE,
            reason=(
                "Integrated Photometric SNR tidak tersedia pada citra domain tampilan / non-linear. "
                "Gunakan data ilmiah linear (FITS/TIFF/RAW) dengan variance map atau gain + read noise."
            ),
            formula=FORMULA_DOCS["integrated_snr"],
        )

    cal = snapshot.calibration
    has_vmap = (
        cal.variance_map is not None
        and isinstance(cal.variance_map, np.ndarray)
        and cal.variance_map.shape == (snapshot.height, snapshot.width)
    )
    has_detector = (
        cal.gain_e_per_adu is not None
        and cal.gain_e_per_adu > 0
        and cal.read_noise_e is not None
        and cal.read_noise_e >= 0
    )

    if not has_vmap and not has_detector:
        return MetricValue(
            name="Integrated Photometric SNR",
            value=None,
            status=MeasurementStatus.NOT_AVAILABLE,
            reason=(
                "Integrated Photometric SNR tidak tersedia: membutuhkan variance map eksplisit "
                "atau parameter detektor (gain & read noise) yang tervalidasi."
            ),
            formula=FORMULA_DOCS["integrated_snr"],
        )

    n_s = int(signal_values.size)
    if n_s <= 0 or n_bg <= 0:
        return MetricValue(
            name="Integrated Photometric SNR",
            value=None,
            status=MeasurementStatus.INSUFFICIENT_DATA,
            reason="Jumlah piksel valid Signal atau Background tidak mencukupi.",
            formula=FORMULA_DOCS["integrated_snr"],
        )

    c_est = _MEDIAN_VARIANCE_FACTOR if bg_estimator == BackgroundEstimator.MEDIAN else 1.0
    net_flux = float(np.sum(signal_values - bg_level))

    if has_vmap:
        vmap = np.asarray(cal.variance_map, dtype=np.float64)
        sig_v = vmap[signal_mask_full]
        sig_v = sig_v[np.isfinite(sig_v) & (sig_v >= 0)]
        bg_v = vmap[bg_mask_full]
        bg_v = bg_v[np.isfinite(bg_v) & (bg_v >= 0)]
        if sig_v.size != n_s or bg_v.size == 0:
            return MetricValue(
                name="Integrated Photometric SNR",
                value=None,
                status=MeasurementStatus.NOT_AVAILABLE,
                reason="Variance map mengandung nilai negatif/NaN pada area ROI.",
                formula=FORMULA_DOCS["integrated_snr"],
            )
        var_signal_sum = float(np.sum(sig_v))
        # Variansi rata-rata background dari variance map * faktor efisiensi estimator median
        var_bg_est = c_est * float(np.sum(bg_v)) / float(bg_v.size ** 2)
        total_var = var_signal_sum + (float(n_s) ** 2) * var_bg_est
        unit_note = "Variance-map propagated"
    else:
        gain = float(cal.gain_e_per_adu)  # type: ignore[arg-type]
        rdnoise = float(cal.read_noise_e)  # type: ignore[arg-type]
        dark_e = (
            float(cal.dark_current_e_per_s) * float(cal.exposure_time_s)
            if (cal.dark_current_e_per_s is not None and cal.exposure_time_s is not None)
            else 0.0
        )
        # Konversi variansi ke satuan ADU^2 agar konsisten dengan net_flux (ADU)
        photon_var_adu2 = np.maximum(signal_values, 0.0) / gain
        rd_var_adu2 = (rdnoise / gain) ** 2
        dark_var_adu2 = max(0.0, dark_e) / (gain ** 2)
        var_signal_sum = float(np.sum(photon_var_adu2 + rd_var_adu2 + dark_var_adu2))
        var_bg_est = c_est * (float(bg_noise) ** 2) / float(n_bg)
        total_var = var_signal_sum + (float(n_s) ** 2) * var_bg_est
        unit_note = f"Detector model (gain={gain:.4g} e-/ADU, rdnoise={rdnoise:.4g} e-)"

    if not math.isfinite(total_var) or total_var <= _ZERO_EPS:
        return MetricValue(
            name="Integrated Photometric SNR",
            value=None,
            status=MeasurementStatus.NOT_AVAILABLE,
            reason="Variansi total fotometri bernilai nol atau tidak valid.",
            formula=FORMULA_DOCS["integrated_snr"],
        )

    snr_val = float(net_flux / math.sqrt(total_var))
    return MetricValue(
        name="Integrated Photometric SNR",
        value=snr_val,
        status=MeasurementStatus.AVAILABLE,
        unit="sigma",
        reason=unit_note,
        formula=FORMULA_DOCS["integrated_snr"],
    )


def run_photometric_analysis(
    snapshot: QuantitativeSourceSnapshot,
    signal_roi: RoiRegion | None,
    background_rois: Sequence[RoiRegion],
    config: PhotometricConfig | None = None,
) -> PhotometricResult:
    """Menjalankan mesin Phase 1 — Photometric Analysis secara penuh dan non-destruktif."""
    t0 = time.perf_counter()
    cfg = config or PhotometricConfig()

    warnings: list[str] = list(snapshot.warnings)
    notes: list[str] = list(snapshot.metadata_notes)

    active_bgs = [bg for bg in background_rois if bg.enabled]
    roi_summary = {
        "signal_roi": signal_roi.to_dict() if signal_roi is not None else None,
        "background_rois": [bg.to_dict() for bg in active_bgs],
    }

    # Cek kanal valid untuk mono vs RGB
    eff_channel = cfg.channel
    if not snapshot.is_color:
        eff_channel = snapshot.available_channels()[0]

    # Optimasi ROI bounding-box crop untuk efisiensi RAM pada citra 20MP+
    all_rois: list[RoiRegion] = []
    if signal_roi is not None and signal_roi.enabled:
        all_rois.append(signal_roi)
    all_rois.extend(active_bgs)

    boxes = [r.bounding_box(snapshot.width, snapshot.height) for r in all_rois]
    valid_boxes = [b for b in boxes if b is not None]
    if valid_boxes:
        cx0 = min(b[0] for b in valid_boxes)
        cy0 = min(b[1] for b in valid_boxes)
        cx1 = max(b[2] for b in valid_boxes)
        cy1 = max(b[3] for b in valid_boxes)
        crop_bbox: tuple[int, int, int, int] | None = (cx0, cy0, cx1, cy1)
    else:
        crop_bbox = None

    plane_crop, channel_desc, ch_warns = extract_analysis_plane(
        snapshot,
        eff_channel,
        crop_bbox=crop_bbox,
    )
    warnings.extend(ch_warns)

    sat_threshold, sat_explicit = _infer_saturation_threshold(snapshot)
    if sat_threshold is not None and not sat_explicit:
        notes.append(f"Ambang saturasi diasumsikan dari kapasitas tipe data ({snapshot.dtype_str}: {sat_threshold:g}).")

    # Deteksi overlap Signal vs Background
    overlap_mask_full, overlapping_bg_ids = detect_roi_overlap(
        signal_roi if (signal_roi and signal_roi.enabled) else None,
        active_bgs,
        width=snapshot.width,
        height=snapshot.height,
    )
    overlap_px = int(np.count_nonzero(overlap_mask_full))
    if overlap_px > 0:
        warnings.append(
            f"Terdeteksi overlap {overlap_px} piksel antara Signal ROI dan Background ROI "
            f"({', '.join(overlapping_bg_ids)}). Piksel overlap dikecualikan dari perhitungan background."
            if cfg.exclude_overlap_from_bg
            else f"Terdeteksi overlap {overlap_px} piksel antara Signal ROI dan Background ROI ({', '.join(overlapping_bg_ids)})."
        )

    # 1. Ekstrak & hitung Signal ROI
    signal_stats: RegionStatistics | None = None
    signal_used = np.empty(0, dtype=np.float64)
    signal_mask_full = np.zeros((snapshot.height, snapshot.width), dtype=bool)
    if signal_roi is None or not signal_roi.enabled:
        warnings.append("Signal ROI belum didefinisikan.")
    else:
        if signal_roi.is_out_of_bounds(snapshot.width, snapshot.height):
            warnings.append("Sebagian Signal ROI berada di luar batas citra dan dipotong ke area valid.")
        sig_crop_mask = (
            signal_roi.to_crop_mask(crop_bbox, snapshot.width, snapshot.height)
            if crop_bbox is not None
            else np.zeros((0, 0), dtype=bool)
        )
        sig_vals = plane_crop[sig_crop_mask] if sig_crop_mask.size > 0 else np.empty(0, dtype=np.float64)
        # Signal ROI TIDAK di-sigma-clip agar piksel puncak hilal tidak terbuang
        signal_stats, signal_used = compute_region_statistics(
            sig_vals,
            region_id=signal_roi.region_id or "S1",
            label=signal_roi.label or "Signal (Hilal)",
            saturation_threshold=sat_threshold,
            sigma_clip=False,
            touches_border=signal_roi.touches_border(snapshot.width, snapshot.height),
            out_of_bounds=signal_roi.is_out_of_bounds(snapshot.width, snapshot.height),
        )
        if crop_bbox is not None and sig_crop_mask.size > 0:
            cx0, cy0, cx1, cy1 = crop_bbox
            finite_crop = np.isfinite(plane_crop)
            signal_mask_full[cy0:cy1, cx0:cx1] = sig_crop_mask & finite_crop
        if signal_stats.invalid_pixels > 0:
            warnings.append(
                f"Signal ROI mengandung {signal_stats.invalid_pixels} piksel NaN/Inf yang otomatis dikecualikan."
            )
        if signal_stats.saturated_pixels > 0:
            warnings.append(
                f"Terdeteksi {signal_stats.saturated_pixels} piksel saturasi/terpotong di dalam Signal ROI."
            )
        if signal_stats.used_pixels < cfg.min_signal_pixels:
            warnings.append(
                f"Jumlah piksel valid Signal ROI terlalu kecil ({signal_stats.used_pixels} < {cfg.min_signal_pixels})."
            )

    # 2. Ekstrak & hitung setiap Background ROI
    bg_region_stats: list[RegionStatistics] = []
    bg_used_arrays: list[np.ndarray] = []
    bg_mask_full = np.zeros((snapshot.height, snapshot.width), dtype=bool)

    if not active_bgs:
        warnings.append("Belum ada Background ROI yang aktif.")
    else:
        for bg in active_bgs:
            oob = bg.is_out_of_bounds(snapshot.width, snapshot.height)
            tb = bg.touches_border(snapshot.width, snapshot.height)
            if oob:
                warnings.append(f"Background ROI {bg.region_id} melampaui tepi citra dan dipotong ke area valid.")
            elif tb:
                warnings.append(f"Background ROI {bg.region_id} menyentuh tepi citra (berisiko terkena vignetting/edge artifact).")

            bg_crop_mask = (
                bg.to_crop_mask(crop_bbox, snapshot.width, snapshot.height)
                if crop_bbox is not None
                else np.zeros((0, 0), dtype=bool)
            )
            if crop_bbox is not None and bg_crop_mask.size > 0 and cfg.exclude_overlap_from_bg and overlap_px > 0:
                cx0, cy0, cx1, cy1 = crop_bbox
                bg_crop_mask = bg_crop_mask & (~overlap_mask_full[cy0:cy1, cx0:cx1])

            bg_vals = plane_crop[bg_crop_mask] if bg_crop_mask.size > 0 else np.empty(0, dtype=np.float64)
            r_stats, r_used = compute_region_statistics(
                bg_vals,
                region_id=bg.region_id,
                label=bg.label or bg.region_id,
                saturation_threshold=sat_threshold,
                sigma_clip=cfg.sigma_clip_enabled,
                sigma_clip_sigma=cfg.sigma_clip_sigma,
                sigma_clip_max_iters=cfg.sigma_clip_max_iters,
                touches_border=tb,
                out_of_bounds=oob,
            )
            bg_region_stats.append(r_stats)
            if r_used.size > 0:
                bg_used_arrays.append(r_used)
            if crop_bbox is not None and bg_crop_mask.size > 0:
                cx0, cy0, cx1, cy1 = crop_bbox
                bg_mask_full[cy0:cy1, cx0:cx1] |= bg_crop_mask & np.isfinite(plane_crop)
            if r_stats.invalid_pixels > 0:
                warnings.append(
                    f"Background ROI {bg.region_id} mengandung {r_stats.invalid_pixels} piksel NaN/Inf yang dikecualikan."
                )
            if r_stats.saturated_pixels > 0:
                warnings.append(
                    f"Background ROI {bg.region_id} mengandung {r_stats.saturated_pixels} piksel saturasi."
                )

    # 3. Gabungkan Background (single atau multiple)
    combined_bg: RegionStatistics | None = None
    combined_bg_vals = np.concatenate(bg_used_arrays) if bg_used_arrays else np.empty(0, dtype=np.float64)
    bg_spatial_std: float | None = None
    bg_spatial_range: float | None = None
    bg_spatial_consistent: bool | None = None

    bg_level_used: float | None = None
    bg_noise_used: float | None = None

    if combined_bg_vals.size > 0:
        # Statistik gabungan seluruh piksel background (tanpa re-clipping ganda karena tiap region sudah di-clip)
        total_bg_px = sum(r.total_pixels for r in bg_region_stats)
        valid_bg_px = sum(r.valid_pixels for r in bg_region_stats)
        invalid_bg_px = sum(r.invalid_pixels for r in bg_region_stats)
        clipped_bg_px = sum(r.clipped_pixels for r in bg_region_stats)
        sat_bg_px = sum(r.saturated_pixels for r in bg_region_stats)

        p5, p25, med_pool, p75, p95 = np.percentile(combined_bg_vals, [5.0, 25.0, 50.0, 75.0, 95.0])
        std_pool = float(np.std(combined_bg_vals, ddof=1)) if combined_bg_vals.size > 1 else 0.0
        mad_pool = compute_mad_sigma(combined_bg_vals)

        valid_regs = [r for r in bg_region_stats if r.used_pixels > 0 and r.median is not None]
        if len(valid_regs) >= 2:
            reg_medians = np.asarray([float(r.median) for r in valid_regs], dtype=np.float64)
            reg_means = np.asarray([float(r.mean) for r in valid_regs if r.mean is not None], dtype=np.float64)
            reg_mads = np.asarray([float(r.robust_sigma_mad) for r in valid_regs if r.robust_sigma_mad is not None], dtype=np.float64)
            reg_stds = np.asarray([float(r.std) for r in valid_regs if r.std is not None], dtype=np.float64)

            bg_spatial_std = float(np.std(reg_medians, ddof=1))
            bg_spatial_range = float(np.max(reg_medians) - np.min(reg_medians))

            if cfg.multi_bg_mode == MultiBackgroundMode.MEDIAN_OF_MEDIANS:
                comb_median = float(np.median(reg_medians))
                comb_mean = float(np.mean(reg_means)) if reg_means.size > 0 else float(np.mean(combined_bg_vals))
                comb_mad = float(np.median(reg_mads)) if reg_mads.size > 0 else mad_pool
                comb_std = float(np.median(reg_stds)) if reg_stds.size > 0 else std_pool
            else:
                comb_median = float(med_pool)
                comb_mean = float(np.mean(combined_bg_vals))
                comb_mad = mad_pool
                comb_std = std_pool

            ref_noise = comb_mad if cfg.noise_estimator == NoiseEstimator.MAD else comb_std
            if ref_noise > _ZERO_EPS:
                bg_spatial_consistent = bg_spatial_range <= (cfg.spatial_inconsistency_factor * ref_noise)
                if not bg_spatial_consistent:
                    warnings.append(
                        f"Ketidakkonsistenan spasial background terdeteksi antar {len(valid_regs)} region: "
                        f"rentang median = {bg_spatial_range:.4g} (> {cfg.spatial_inconsistency_factor:.1f} × σ_b = {cfg.spatial_inconsistency_factor * ref_noise:.4g}). "
                        f"Kemungkinan ada gradien langit kuat atau kontaminasi awan/cahaya."
                    )
            else:
                bg_spatial_consistent = bg_spatial_range <= _ZERO_EPS
                if not bg_spatial_consistent:
                    warnings.append(
                        f"Background ROI berbeda level antar region (rentang median = {bg_spatial_range:.4g}) sementara noise lokal ≈ 0."
                    )
        else:
            comb_median = float(med_pool)
            comb_mean = float(np.mean(combined_bg_vals))
            comb_mad = mad_pool
            comb_std = std_pool
            bg_spatial_consistent = True

        combined_bg = RegionStatistics(
            region_id="BG_COMBINED",
            label=f"Combined Background ({len(valid_regs)} region)",
            total_pixels=total_bg_px,
            valid_pixels=valid_bg_px,
            invalid_pixels=invalid_bg_px,
            clipped_pixels=clipped_bg_px,
            used_pixels=int(combined_bg_vals.size),
            saturated_pixels=sat_bg_px,
            saturation_threshold=sat_threshold,
            mean=comb_mean,
            median=comb_median,
            std=comb_std,
            robust_sigma_mad=comb_mad,
            minimum=float(np.min(combined_bg_vals)),
            maximum=float(np.max(combined_bg_vals)),
            p5=float(p5),
            p25=float(p25),
            p75=float(p75),
            p95=float(p95),
            integrated_intensity=float(np.sum(combined_bg_vals)),
            touches_border=any(r.touches_border for r in bg_region_stats),
            out_of_bounds=any(r.out_of_bounds for r in bg_region_stats),
        )

        if combined_bg.used_pixels < cfg.min_background_pixels:
            warnings.append(
                f"Jumlah piksel valid Background terlalu kecil ({combined_bg.used_pixels} < {cfg.min_background_pixels})."
            )

        bg_level_used = (
            combined_bg.median if cfg.background_estimator == BackgroundEstimator.MEDIAN else combined_bg.mean
        )
        bg_noise_used = (
            combined_bg.robust_sigma_mad if cfg.noise_estimator == NoiseEstimator.MAD else combined_bg.std
        )

    # 4. Hitung metrik fotometrik utama
    sig_level_used = signal_stats.mean if (signal_stats and signal_stats.used_pixels > 0) else None
    sig_noise_used = (
        (signal_stats.robust_sigma_mad if cfg.noise_estimator == NoiseEstimator.MAD else signal_stats.std)
        if (signal_stats and signal_stats.used_pixels > 0)
        else None
    )

    ready = (
        signal_stats is not None
        and combined_bg is not None
        and signal_stats.used_pixels >= cfg.min_signal_pixels
        and combined_bg.used_pixels >= cfg.min_background_pixels
        and sig_level_used is not None
        and bg_level_used is not None
        and bg_noise_used is not None
    )

    net_flux: float | None = None
    if signal_used.size > 0 and bg_level_used is not None:
        net_flux = float(np.sum(signal_used - bg_level_used))

    if not ready:
        missing_reason = (
            "Data tidak mencukupi: pastikan Signal ROI dan minimal satu Background ROI "
            "memiliki jumlah piksel valid yang memadai."
        )
        local_snr = MetricValue("Local SNR Estimate", None, MeasurementStatus.INSUFFICIENT_DATA, reason=missing_reason, formula=FORMULA_DOCS["local_snr"])
        integrated_snr = MetricValue("Integrated Photometric SNR", None, MeasurementStatus.NOT_AVAILABLE, reason=missing_reason, formula=FORMULA_DOCS["integrated_snr"])
        cnr = MetricValue("CNR", None, MeasurementStatus.INSUFFICIENT_DATA, reason=missing_reason, formula=FORMULA_DOCS["cnr"])
        rel_contrast = MetricValue("Relative Contrast", None, MeasurementStatus.INSUFFICIENT_DATA, reason=missing_reason, formula=FORMULA_DOCS["relative_contrast"])
        weber_contrast = MetricValue("Weber Contrast", None, MeasurementStatus.INSUFFICIENT_DATA, reason=missing_reason, formula=FORMULA_DOCS["weber_contrast"])
    else:
        assert sig_level_used is not None and bg_level_used is not None and bg_noise_used is not None
        diff = float(sig_level_used - bg_level_used)

        # A. Local SNR Estimate (mempertahankan tanda positif/negatif)
        if bg_noise_used <= _ZERO_EPS or not math.isfinite(bg_noise_used):
            local_snr = MetricValue(
                name="Local SNR Estimate",
                value=None,
                status=MeasurementStatus.NOT_AVAILABLE,
                reason="Estimasi noise background (sigma_b) bernilai 0 atau tidak valid; pembagian dengan nol dicegah.",
                formula=FORMULA_DOCS["local_snr"],
            )
            warnings.append("Noise background (sigma_b) = 0; Local SNR ditandai NOT AVAILABLE.")
        else:
            local_snr = MetricValue(
                name="Local SNR Estimate",
                value=float(diff / bg_noise_used),
                status=MeasurementStatus.AVAILABLE,
                unit="sigma",
                reason=f"Estimator: mu_s=mean, mu_b={cfg.background_estimator.value.lower()}, sigma_b={cfg.noise_estimator.value}",
                formula=FORMULA_DOCS["local_snr"],
            )

        # B. Integrated Photometric SNR (hanya bila syarat ilmiah terpenuhi)
        integrated_snr = _compute_integrated_snr(
            snapshot=snapshot,
            signal_values=signal_used,
            signal_mask_full=signal_mask_full,
            bg_mask_full=bg_mask_full,
            bg_level=bg_level_used,
            bg_noise=bg_noise_used,
            n_bg=combined_bg.used_pixels if combined_bg else 0,
            bg_estimator=cfg.background_estimator,
        )

        # C. CNR
        s_noise = float(sig_noise_used) if sig_noise_used is not None else 0.0
        cnr_denom = math.sqrt(s_noise * s_noise + bg_noise_used * bg_noise_used)
        if cnr_denom <= _ZERO_EPS or not math.isfinite(cnr_denom):
            cnr = MetricValue(
                name="CNR",
                value=None,
                status=MeasurementStatus.NOT_AVAILABLE,
                reason="Penyebut CNR sqrt(sigma_s^2 + sigma_b^2) bernilai 0.",
                formula=FORMULA_DOCS["cnr"],
            )
        else:
            cnr = MetricValue(
                name="CNR",
                value=float(abs(diff) / cnr_denom),
                status=MeasurementStatus.AVAILABLE,
                unit="ratio",
                reason="Contrast-to-Noise Ratio absolut",
                formula=FORMULA_DOCS["cnr"],
            )

        # D. Relative Contrast
        rel_denom = sig_level_used + bg_level_used
        if abs(rel_denom) <= _ZERO_EPS or not math.isfinite(rel_denom):
            rel_contrast = MetricValue(
                name="Relative Contrast",
                value=None,
                status=MeasurementStatus.NOT_AVAILABLE,
                reason="Penyebut (mu_s + mu_b) mendekati nol.",
                formula=FORMULA_DOCS["relative_contrast"],
            )
        else:
            rel_contrast = MetricValue(
                name="Relative Contrast",
                value=float(diff / rel_denom),
                status=MeasurementStatus.AVAILABLE,
                unit="ratio",
                formula=FORMULA_DOCS["relative_contrast"],
            )

        # E. Weber Contrast (hanya valid bila background positif dan tidak mendekati nol relatif terhadap noise)
        weber_floor = max(1e-6, 0.25 * float(bg_noise_used))
        if bg_level_used <= weber_floor or not math.isfinite(bg_level_used):
            weber_contrast = MetricValue(
                name="Weber Contrast",
                value=None,
                status=MeasurementStatus.NOT_AVAILABLE,
                reason="Weber Contrast tidak tersedia bila background (mu_b) <= 0 atau mendekati nol dibanding noise (<= 0.25 × sigma_b).",
                formula=FORMULA_DOCS["weber_contrast"],
            )
        else:
            weber_contrast = MetricValue(
                name="Weber Contrast",
                value=float(diff / bg_level_used),
                status=MeasurementStatus.AVAILABLE,
                unit="ratio",
                formula=FORMULA_DOCS["weber_contrast"],
            )

    histogram = _build_histogram(signal_used, combined_bg_vals, cfg.histogram_bins)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    return PhotometricResult(
        filename=snapshot.filename,
        source_layer=snapshot.source_layer,
        source_domain=snapshot.source_domain,
        data_class=snapshot.data_class,
        channel_used=eff_channel,
        channel_description=channel_desc,
        source_dtype=snapshot.dtype_str,
        image_width=snapshot.width,
        image_height=snapshot.height,
        config=cfg,
        signal_stats=signal_stats,
        background_regions=tuple(bg_region_stats),
        combined_background=combined_bg,
        signal_level_used=sig_level_used,
        background_level_used=bg_level_used,
        background_noise_used=bg_noise_used,
        signal_noise_used=sig_noise_used,
        net_flux=net_flux,
        local_snr=local_snr,
        integrated_snr=integrated_snr,
        cnr=cnr,
        relative_contrast=rel_contrast,
        weber_contrast=weber_contrast,
        bg_spatial_median_std=bg_spatial_std,
        bg_spatial_median_range=bg_spatial_range,
        bg_spatial_consistent=bg_spatial_consistent,
        overlap_pixel_count=overlap_px,
        overlapping_bg_ids=overlapping_bg_ids,
        histogram=histogram,
        warnings=tuple(dict.fromkeys(warnings)),
        notes=tuple(dict.fromkeys(notes)),
        elapsed_ms=elapsed_ms,
        roi_summary=roi_summary,
    )
