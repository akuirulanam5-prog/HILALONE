"""Modul segmentasi sabit terverifikasi & audit topologi untuk Phase 2.

Prinsip wajib:
  * TIDAK pernah menggunakan bounding box YOLO sebagai mask morfometri.
  * Mendukung polaritas terang-di-atas-langit maupun gelap-di-atas-langit.
  * TIDAK pernah menggabungkan komponen terpisah secara diam-diam.
"""

from __future__ import annotations

import cv2
import numpy as np
from skimage.filters import threshold_local, threshold_otsu
from skimage.measure import label as sk_label

from hilalone.quantitative.phase2.models import (
    Phase2Config,
    SegmentationMethod,
    SegmentationQuality,
    SignalPolarity,
)


def generate_segmentation_mask(
    plane: np.ndarray,
    *,
    config: Phase2Config,
    working_roi_mask: np.ndarray | None = None,
    manual_mask: np.ndarray | None = None,
    bg_level: float | None = None,
    bg_sigma: float | None = None,
) -> tuple[np.ndarray, float | None, tuple[str, ...]]:
    """Menghasilkan mask biner segmentasi kandidat hilal beserta ambang yang dipakai."""
    h, w = plane.shape[:2]
    warnings: list[str] = []
    finite = np.isfinite(plane)
    roi = finite if working_roi_mask is None else (finite & np.asarray(working_roi_mask, dtype=bool))

    if config.segmentation_method == SegmentationMethod.MANUAL:
        if manual_mask is None:
            warnings.append("Mode segmentasi MANUAL dipilih tetapi belum ada mask manual.")
            return np.zeros((h, w), dtype=bool), None, tuple(warnings)
        m = np.asarray(manual_mask, dtype=bool)
        if m.shape != (h, w):
            raise ValueError(f"Dimensi manual_mask {m.shape} tidak cocok dengan citra {(h, w)}.")
        return m & finite, None, tuple(warnings)

    vals = plane[roi]
    if vals.size < 3:
        warnings.append("Area ROI segmentasi terlalu kecil atau seluruhnya tidak valid (NaN/Inf).")
        return np.zeros((h, w), dtype=bool), None, tuple(warnings)

    threshold_used: float | None = None
    out = np.zeros((h, w), dtype=bool)

    if config.segmentation_method == SegmentationMethod.GLOBAL_THRESHOLD:
        if config.polarity == SignalPolarity.MANUAL_RANGE:
            lo = config.manual_range_low if config.manual_range_low is not None else float(np.percentile(vals, 50))
            hi = config.manual_range_high if config.manual_range_high is not None else float(np.max(vals))
            if lo > hi:
                lo, hi = hi, lo
            out = roi & (plane >= lo) & (plane <= hi)
            threshold_used = float(lo)
        else:
            thr = (
                float(config.manual_threshold)
                if config.manual_threshold is not None
                else float(np.percentile(vals, 85.0 if config.polarity == SignalPolarity.BRIGHTER_THAN_BG else 15.0))
            )
            threshold_used = thr
            if config.polarity == SignalPolarity.DARKER_THAN_BG:
                out = roi & (plane <= thr)
            else:
                out = roi & (plane >= thr)

    elif config.segmentation_method == SegmentationMethod.OTSU:
        if float(np.max(vals) - np.min(vals)) <= 1e-12:
            warnings.append("Intensitas dalam ROI konstan; ambang Otsu tidak dapat memisahkan objek.")
            return out, None, tuple(warnings)
        thr = float(threshold_otsu(vals))
        threshold_used = thr
        if config.polarity == SignalPolarity.DARKER_THAN_BG:
            out = roi & (plane <= thr)
        else:
            out = roi & (plane >= thr)

    elif config.segmentation_method in (SegmentationMethod.BACKGROUND_RELATIVE, SegmentationMethod.ASSISTED):
        if bg_level is None or bg_sigma is None:
            # Estimasi lokal dari tepi/kuartil ROI jika Phase 1 background belum diberikan
            med = float(np.median(vals))
            mad = float(1.4826 * np.median(np.abs(vals - med)))
            eff_bg = med if bg_level is None else float(bg_level)
            eff_sig = mad if bg_sigma is None else float(bg_sigma)
            warnings.append(
                "Statistik background Phase 1 tidak diberikan; ambang relatif diestimasi dari median & MAD lokal ROI."
            )
        else:
            eff_bg = float(bg_level)
            eff_sig = float(bg_sigma)

        if eff_sig <= 1e-12:
            # Bila background konstan (mis. uji sintetis noise=0), fallback ke midpoint antara background dan ekstrem sinyal
            if config.polarity == SignalPolarity.DARKER_THAN_BG:
                ext = float(np.min(vals))
                thr = 0.5 * (eff_bg + ext)
                out = roi & (plane < thr)
            else:
                ext = float(np.max(vals))
                thr = 0.5 * (eff_bg + ext)
                out = roi & (plane > thr)
            threshold_used = float(thr)
            warnings.append("Noise background = 0; ambang relatif menggunakan titik tengah intensitas.")
        else:
            if config.polarity == SignalPolarity.DARKER_THAN_BG:
                thr = eff_bg - float(config.bg_k_sigma) * eff_sig
                out = roi & (plane <= thr)
            else:
                thr = eff_bg + float(config.bg_k_sigma) * eff_sig
                out = roi & (plane >= thr)
            threshold_used = float(thr)

    elif config.segmentation_method == SegmentationMethod.ADAPTIVE_LOCAL:
        blk = int(config.adaptive_block_size)
        if blk < 3:
            blk = 3
        if blk % 2 == 0:
            blk += 1
        # Kerjakan pada crop ROI agar cepat pada citra resolusi tinggi
        ys, xs = np.nonzero(roi)
        y0, y1 = int(ys.min()), int(ys.max()) + 1
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        sub = plane[y0:y1, x0:x1].copy()
        if not np.all(np.isfinite(sub)):
            med_fill = float(np.nanmedian(sub))
            sub = np.where(np.isfinite(sub), sub, med_fill)
        blk_eff = min(blk, max(3, (min(sub.shape[0], sub.shape[1]) // 2) * 2 - 1))
        if blk_eff % 2 == 0:
            blk_eff = max(3, blk_eff - 1)
        loc_thr = threshold_local(sub, block_size=blk_eff, method="gaussian", offset=float(config.adaptive_offset))
        sub_roi = roi[y0:y1, x0:x1]
        if config.polarity == SignalPolarity.DARKER_THAN_BG:
            sub_mask = sub_roi & (sub <= loc_thr)
        else:
            sub_mask = sub_roi & (sub >= loc_thr)
        out[y0:y1, x0:x1] = sub_mask
        threshold_used = float(np.median(loc_thr[sub_roi])) if np.any(sub_roi) else None

    return out, threshold_used, tuple(warnings)


def audit_mask_topology(
    mask: np.ndarray,
    *,
    method_used: SegmentationMethod,
    threshold_used: float | None,
    selected_component_index: int | None = None,
) -> tuple[np.ndarray, SegmentationQuality, tuple[tuple[tuple[float, float], ...], ...]]:
    """Mengaudit topologi mask (komponen terhubung, lubang, kontak tepi) tanpa menggabungkan komponen.

    Mengembalikan ``(primary_component_mask, SegmentationQuality, contours_xy)``.
    """
    m = np.asarray(mask, dtype=bool)
    h, w = m.shape
    total_px = int(np.count_nonzero(m))
    warnings: list[str] = []

    if total_px == 0:
        q = SegmentationQuality(
            total_mask_pixels=0,
            primary_component_pixels=0,
            connected_components=0,
            hole_count=0,
            touches_border=False,
            threshold_used=threshold_used,
            method_used=method_used,
            component_areas=(),
            warnings=("Mask segmentasi kosong (0 piksel). Periksa ambang, polaritas, atau gambar mask manual.",),
        )
        return np.zeros((h, w), dtype=bool), q, ()

    # Connected components (8-connectivity)
    labeled, num_cc = sk_label(m, connectivity=2, return_num=True)
    counts = np.bincount(labeled.ravel())[1:]  # indeks 0 = background
    order = np.argsort(-counts)  # urut dari area terbesar ke terkecil
    sorted_areas = tuple(int(counts[idx]) for idx in order)

    if num_cc > 1:
        warnings.append(
            f"Terdeteksi {num_cc} komponen terpisah pada mask (area: {list(sorted_areas[:5])}). "
            f"Sistem TIDAK menggabungkan komponen secara otomatis; pengukuran centerline & ketebalan menggunakan komponen terpilih."
        )

    pick_rank = 0
    if selected_component_index is not None and 0 <= selected_component_index < len(order):
        pick_rank = int(selected_component_index)
    primary_label = int(order[pick_rank]) + 1
    primary_mask = labeled == primary_label
    primary_px = int(np.count_nonzero(primary_mask))

    # Cek kontak tepi
    touches_border = bool(
        np.any(primary_mask[0, :])
        or np.any(primary_mask[-1, :])
        or np.any(primary_mask[:, 0])
        or np.any(primary_mask[:, -1])
    )
    if touches_border:
        warnings.append("Mask sabit menyentuh tepi citra; panjang, kontur, dan luas mungkin terpotong.")

    # Ekstrak kontur & hitung lubang pada komponen utama
    u8 = primary_mask.astype(np.uint8) * 255
    contours, hierarchy = cv2.findContours(u8, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    hole_count = 0
    contours_xy: list[tuple[tuple[float, float], ...]] = []
    if hierarchy is not None and len(contours) > 0:
        hier = hierarchy[0]
        for idx, cnt in enumerate(contours):
            parent = int(hier[idx][3])
            if parent >= 0:
                hole_count += 1
            pts = tuple((float(pt[0][0]), float(pt[0][1])) for pt in cnt)
            if pts:
                contours_xy.append(pts)
    if hole_count > 0:
        warnings.append(
            f"Mask komponen utama memiliki {hole_count} lubang internal (noise/hole); verifikasi kualitas segmentasi."
        )

    if primary_px < 10:
        warnings.append(f"Area komponen utama sangat kecil ({primary_px} piksel); pengukuran morfometri berisiko tidak stabil.")

    quality = SegmentationQuality(
        total_mask_pixels=total_px,
        primary_component_pixels=primary_px,
        connected_components=int(num_cc),
        hole_count=int(hole_count),
        touches_border=touches_border,
        threshold_used=threshold_used,
        method_used=method_used,
        component_areas=sorted_areas,
        warnings=tuple(warnings),
    )
    return primary_mask, quality, tuple(contours_xy)


def edit_mask_brush(
    mask: np.ndarray,
    center_xy: tuple[float, float],
    radius_px: float,
    *,
    erase: bool = False,
) -> np.ndarray:
    """Mengembalikan salinan mask yang ditambah/dihapus dengan kuas lingkaran."""
    out = np.asarray(mask, dtype=bool).copy()
    u8 = out.astype(np.uint8)
    cx = int(round(center_xy[0]))
    cy = int(round(center_xy[1]))
    rad = max(1, int(round(radius_px)))
    cv2.circle(u8, (cx, cy), rad, 0 if erase else 1, thickness=-1)
    return u8.astype(bool)


def edit_mask_polygon(
    mask: np.ndarray,
    polygon_xy: list[tuple[float, float]] | tuple[tuple[float, float], ...],
    *,
    erase: bool = False,
) -> np.ndarray:
    """Mengembalikan salinan mask yang ditambah/dihapus dengan area poligon."""
    out = np.asarray(mask, dtype=bool).copy()
    if len(polygon_xy) < 3:
        return out
    u8 = out.astype(np.uint8)
    pts = np.round(np.asarray(polygon_xy, dtype=np.float64)).astype(np.int32).reshape((-1, 1, 2))
    cv2.fillPoly(u8, [pts], 0 if erase else 1)
    return u8.astype(bool)
