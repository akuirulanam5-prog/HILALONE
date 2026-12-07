"""Pengukuran ketebalan sabit (EDT Medial-Axis & Perpendicular Cross-Section) sepanjang centerline.

Prinsip ilmiah:
  * Menggunakan koordinat tepi setengah-piksel agar pita diskret selebar W piksel terukur tepat W piksel.
  * Memisahkan statistik penuh (full) dan interior (dengan endpoint guard default 5%).
  * Pengukuran ketebalan tidak valid ditandai ``valid=False`` dan ``None`` — tidak pernah diganti ``0``.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.ndimage import distance_transform_edt

from hilalone.quantitative.phase2.models import (
    CenterlineResult,
    CrossSectionSample,
    PixelScaleCalibration,
    ThicknessResult,
    ThicknessSummaryStats,
)


def _summarize_values(values: list[float | None]) -> ThicknessSummaryStats:
    total = len(values)
    valid = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    n_val = len(valid)
    n_inv = total - n_val
    if n_val == 0:
        return ThicknessSummaryStats(
            sample_count=total,
            valid_count=0,
            invalid_count=n_inv,
            max_val=None,
            min_val=None,
            mean_val=None,
            median_val=None,
            std_val=None,
            mad_val=None,
            p10=None,
            p25=None,
            p75=None,
            p90=None,
        )
    arr = np.asarray(valid, dtype=np.float64)
    p10, p25, med, p75, p90 = np.percentile(arr, [10.0, 25.0, 50.0, 75.0, 90.0])
    mad_sig = float(1.4826 * np.median(np.abs(arr - med)))
    std_val = float(np.std(arr, ddof=1)) if n_val > 1 else 0.0
    return ThicknessSummaryStats(
        sample_count=total,
        valid_count=n_val,
        invalid_count=n_inv,
        max_val=float(np.max(arr)),
        min_val=float(np.min(arr)),
        mean_val=float(np.mean(arr)),
        median_val=float(med),
        std_val=std_val,
        mad_val=mad_sig,
        p10=float(p10),
        p25=float(p25),
        p75=float(p75),
        p90=float(p90),
    )


def _ray_boundary_distance(
    mask_sub: np.ndarray,
    x0: float,
    y0: float,
    nx: float,
    ny: float,
    *,
    max_steps_px: float,
    step: float = 0.25,
) -> tuple[float | None, tuple[float, float] | None, bool]:
    """Menelusuri sinar dari ``(x0, y0)`` sepanjang ``(nx, ny)`` hingga keluar dari mask biner.

    Setiap piksel ``(ix, iy)`` mencakup kotak ``[ix - 0.5, ix + 0.5) x [iy - 0.5, iy + 0.5)``.
    Mengembalikan ``(distance_px, hit_xy_sub, hit_border)`` dengan penyempurnaan biseksi subpiksel.
    """
    h, w = mask_sub.shape

    def _inside(px: float, py: float) -> tuple[bool, bool]:
        ix = int(math.floor(px + 0.5))
        iy = int(math.floor(py + 0.5))
        if ix < 0 or iy < 0 or ix >= w or iy >= h:
            return False, True
        return bool(mask_sub[iy, ix]), False

    in0, oob0 = _inside(x0, y0)
    if oob0 or not in0:
        return None, None, oob0

    t_in = 0.0
    t = step
    while t <= max_steps_px:
        px = x0 + t * nx
        py = y0 + t * ny
        inside, oob = _inside(px, py)
        if not inside:
            if oob:
                # Sinar langsung menyentuh tepi citra saat masih di dalam mask
                return None, None, True
            # Biseksi 8 langkah -> akurasi < 0.002 px pada batas piksel
            lo, hi = t_in, t
            for _ in range(8):
                mid = 0.5 * (lo + hi)
                mid_in, _ = _inside(x0 + mid * nx, y0 + mid * ny)
                if mid_in:
                    lo = mid
                else:
                    hi = mid
            dist = 0.5 * (lo + hi)
            return dist, (x0 + dist * nx, y0 + dist * ny), False
        t_in = t
        t += step
    return None, None, True


def measure_crescent_thickness(
    primary_mask: np.ndarray,
    centerline: CenterlineResult,
    *,
    sampling_step_px: float = 2.0,
    endpoint_guard_percent: float = 5.0,
    calibration: PixelScaleCalibration | None = None,
) -> ThicknessResult:
    """Mengukur profil ketebalan sabit dengan metode Perpendicular Cross-Section dan EDT Medial-Axis."""
    cal = calibration or PixelScaleCalibration()
    sx = float(cal.scale_x) if cal.enabled else 1.0
    sy = float(cal.scale_y) if cal.enabled else 1.0
    step_px = max(0.5, float(sampling_step_px))
    guard_pct = max(0.0, min(40.0, float(endpoint_guard_percent)))
    warnings: list[str] = []

    pts = centerline.points_xy
    arc_px = centerline.arc_positions_px
    if len(pts) < 2 or not arc_px:
        empty = _summarize_values([])
        return ThicknessResult(
            samples=(),
            cross_section_full_px=empty,
            cross_section_interior_px=empty,
            cross_section_full_cal=empty,
            cross_section_interior_cal=empty,
            edt_full_px=empty,
            edt_interior_px=empty,
            max_thickness_location_xy=None,
            endpoint_guard_percent=guard_pct,
            sampling_step_px=step_px,
            warnings=("Centerline terlalu pendek untuk pengukuran ketebalan.",),
        )

    # Crop ketat dengan padding 4 px agar EDT & ray-casting sangat cepat
    ys, xs = np.nonzero(primary_mask)
    h, w = primary_mask.shape
    pad = 4
    y0 = max(0, int(ys.min()) - pad)
    y1 = min(h, int(ys.max()) + pad + 1)
    x0 = max(0, int(xs.min()) - pad)
    x1 = min(w, int(xs.max()) + pad + 1)
    sub_mask = np.asarray(primary_mask[y0:y1, x0:x1], dtype=bool)
    edt_sub = distance_transform_edt(sub_mask)
    max_ray = float(math.hypot(sub_mask.shape[1], sub_mask.shape[0])) + 2.0

    pts_arr = np.asarray(pts, dtype=np.float64)
    arc_arr = np.asarray(arc_px, dtype=np.float64)
    total_len = float(arc_arr[-1])

    # Bangun titik sampel sepanjang centerline pada interval seragam
    if total_len <= step_px:
        sample_arcs = np.linspace(0.0, total_len, max(2, len(pts_arr)))
    else:
        n_samp = max(2, int(math.floor(total_len / step_px)) + 1)
        sample_arcs = np.linspace(0.0, total_len, n_samp)

    # Interpolasi posisi centerline (x(s), y(s))
    sx_pts = np.interp(sample_arcs, arc_arr, pts_arr[:, 0])
    sy_pts = np.interp(sample_arcs, arc_arr, pts_arr[:, 1])

    # Estimasi tangen lokal menggunakan jendela halus ±window agar kebal tangga piksel (staircase)
    n_s = len(sample_arcs)
    win = max(1, min(4, n_s // 6))
    guard_frac = guard_pct / 100.0

    samples: list[CrossSectionSample] = []
    for i in range(n_s):
        i_prev = max(0, i - win)
        i_next = min(n_s - 1, i + win)
        tx = float(sx_pts[i_next] - sx_pts[i_prev])
        ty = float(sy_pts[i_next] - sy_pts[i_prev])
        tnorm = math.hypot(tx, ty)

        cx = float(sx_pts[i])
        cy = float(sy_pts[i])
        frac = float(sample_arcs[i] / total_len) if total_len > 1e-12 else 0.5
        is_interior = (frac >= guard_frac) and (frac <= (1.0 - guard_frac))

        # EDT medial-axis width: koreksi setengah-piksel batas diskret -> 2 * max(0.5, edt - 0.5)
        ix_s = int(round(cx)) - x0
        iy_s = int(round(cy)) - y0
        if 0 <= iy_s < sub_mask.shape[0] and 0 <= ix_s < sub_mask.shape[1] and sub_mask[iy_s, ix_s]:
            edt_val = float(edt_sub[iy_s, ix_s])
            edt_w_px: float | None = max(1.0, 2.0 * (edt_val - 0.5))
        else:
            edt_w_px = None

        if tnorm <= 1e-9:
            samples.append(
                CrossSectionSample(
                    sample_index=i,
                    arc_position_px=float(sample_arcs[i]),
                    arc_fraction=frac,
                    center_xy=(cx, cy),
                    normal_xy=(0.0, 0.0),
                    p_pos_xy=None,
                    p_neg_xy=None,
                    cross_section_width_px=None,
                    cross_section_width_cal=None,
                    edt_width_px=edt_w_px,
                    edt_width_cal=(edt_w_px * math.sqrt(sx * sy)) if edt_w_px is not None else None,
                    is_interior=is_interior,
                    valid=False,
                    invalid_reason="Vektor tangen lokal degenerasi (panjang 0).",
                )
            )
            continue

        # Normal satuan tegak lurus tangen
        nx = -ty / tnorm
        ny = tx / tnorm
        # Skala kalibrasi sepanjang arah normal (akurat untuk piksel anisotropik!)
        normal_cal_scale = math.hypot(nx * sx, ny * sy)
        edt_w_cal = (edt_w_px * normal_cal_scale) if edt_w_px is not None else None

        d_pos, p_pos_sub, oob_pos = _ray_boundary_distance(
            sub_mask, cx - x0, cy - y0, nx, ny, max_steps_px=max_ray
        )
        d_neg, p_neg_sub, oob_neg = _ray_boundary_distance(
            sub_mask, cx - x0, cy - y0, -nx, -ny, max_steps_px=max_ray
        )

        if d_pos is None or d_neg is None or p_pos_sub is None or p_neg_sub is None:
            reason = (
                "Irisan tegak lurus mencapai tepi citra sebelum batas mask."
                if (oob_pos or oob_neg)
                else "Titik centerline berada di luar batas mask atau batas tidak ditemukan."
            )
            samples.append(
                CrossSectionSample(
                    sample_index=i,
                    arc_position_px=float(sample_arcs[i]),
                    arc_fraction=frac,
                    center_xy=(cx, cy),
                    normal_xy=(nx, ny),
                    p_pos_xy=None,
                    p_neg_xy=None,
                    cross_section_width_px=None,
                    cross_section_width_cal=None,
                    edt_width_px=edt_w_px,
                    edt_width_cal=edt_w_cal,
                    is_interior=is_interior,
                    valid=False,
                    invalid_reason=reason,
                )
            )
            continue

        w_px = float(d_pos + d_neg)
        p_pos = (float(p_pos_sub[0] + x0), float(p_pos_sub[1] + y0))
        p_neg = (float(p_neg_sub[0] + x0), float(p_neg_sub[1] + y0))
        w_cal = float(math.hypot((p_pos[0] - p_neg[0]) * sx, (p_pos[1] - p_neg[1]) * sy))

        samples.append(
            CrossSectionSample(
                sample_index=i,
                arc_position_px=float(sample_arcs[i]),
                arc_fraction=frac,
                center_xy=(cx, cy),
                normal_xy=(nx, ny),
                p_pos_xy=p_pos,
                p_neg_xy=p_neg,
                cross_section_width_px=w_px,
                cross_section_width_cal=w_cal,
                edt_width_px=edt_w_px,
                edt_width_cal=edt_w_cal,
                is_interior=is_interior,
                valid=True,
                invalid_reason="",
            )
        )

    cs_full_px = _summarize_values([s.cross_section_width_px for s in samples])
    cs_int_px = _summarize_values([s.cross_section_width_px for s in samples if s.is_interior])
    cs_full_cal = _summarize_values([s.cross_section_width_cal for s in samples])
    cs_int_cal = _summarize_values([s.cross_section_width_cal for s in samples if s.is_interior])
    edt_full_px = _summarize_values([s.edt_width_px for s in samples])
    edt_int_px = _summarize_values([s.edt_width_px for s in samples if s.is_interior])

    # Lokasi ketebalan maksimum
    valid_samples = [s for s in samples if s.valid and s.cross_section_width_px is not None]
    max_loc: tuple[float, float] | None = None
    if valid_samples:
        best = max(valid_samples, key=lambda s: float(s.cross_section_width_px or -1.0))
        max_loc = best.center_xy
    else:
        warnings.append("Tidak ada sampel irisan ketebalan tegak lurus yang valid.")

    if cs_full_px.invalid_count > 0:
        warnings.append(
            f"{cs_full_px.invalid_count} dari {cs_full_px.sample_count} sampel irisan ketebalan tidak valid "
            f"(tidak diganti dengan 0)."
        )
    if cs_full_px.max_val is not None and cs_full_px.max_val <= 3.5:
        warnings.append(
            f"Sabit sangat tipis (ketebalan maksimum {cs_full_px.max_val:.2f} px); ketidakpastian diskretisasi ±1 piksel signifikan."
        )

    return ThicknessResult(
        samples=tuple(samples),
        cross_section_full_px=cs_full_px,
        cross_section_interior_px=cs_int_px,
        cross_section_full_cal=cs_full_cal,
        cross_section_interior_cal=cs_int_cal,
        edt_full_px=edt_full_px,
        edt_interior_px=edt_int_px,
        max_thickness_location_xy=max_loc,
        endpoint_guard_percent=guard_pct,
        sampling_step_px=step_px,
        warnings=tuple(warnings),
    )
