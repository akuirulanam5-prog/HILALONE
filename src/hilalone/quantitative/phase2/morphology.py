"""Perhitungan area, Feret diameter (rotating calipers), kontur, regionprops, dan kalibrasi skala Phase 2."""

from __future__ import annotations

import math

import cv2
import numpy as np
from skimage.measure import regionprops

from hilalone.quantitative.phase2.models import (
    DimensionalMorphologyResult,
    PixelScaleCalibration,
)


def _compute_feret_diameters(
    points_xy: np.ndarray,
    *,
    scale_x: float = 1.0,
    scale_y: float = 1.0,
) -> tuple[
    float | None,
    float | None,
    tuple[tuple[float, float], tuple[float, float]] | None,
    float | None,
    float | None,
]:
    """Menghitung Max Feret dan Min Feret Diameter (px & terkalibrasi) via Convex Hull."""
    if points_xy.shape[0] < 2:
        return None, None, None, None, None

    pts_f = np.asarray(points_xy, dtype=np.float32)
    hull = cv2.convexHull(pts_f).reshape(-1, 2).astype(np.float64)
    n = hull.shape[0]
    if n < 2:
        return 0.0, 0.0, None, 0.0, 0.0

    # Max Feret (px & cal) pada pasangan titik convex hull (hull biasanya < 200 titik -> sangat cepat)
    dx = hull[:, 0:1] - hull[None, :, 0]
    dy = hull[:, 1:2] - hull[None, :, 1]
    dist_px = np.hypot(dx, dy)
    flat_idx = int(np.argmax(dist_px))
    i_max, j_max = divmod(flat_idx, n)
    max_feret_px = float(dist_px[i_max, j_max])
    max_pair = (
        (float(hull[i_max, 0]), float(hull[i_max, 1])),
        (float(hull[j_max, 0]), float(hull[j_max, 1])),
    )

    dist_cal = np.hypot(dx * scale_x, dy * scale_y)
    max_feret_cal = float(np.max(dist_cal))

    # Min Feret: proyeksi minimum hull terhadap garis normal setiap sisi convex hull (rotating calipers)
    if n == 2:
        return max_feret_px, max_feret_cal, max_pair, 0.0, 0.0

    min_feret_px = float("inf")
    min_feret_cal = float("inf")
    hull_cal = np.column_stack([hull[:, 0] * scale_x, hull[:, 1] * scale_y])

    for i in range(n):
        j = (i + 1) % n
        # Pixel space
        ex = hull[j, 0] - hull[i, 0]
        ey = hull[j, 1] - hull[i, 1]
        elen = math.hypot(ex, ey)
        if elen > 1e-12:
            nx, ny = -ey / elen, ex / elen
            proj = hull[:, 0] * nx + hull[:, 1] * ny
            span = float(np.max(proj) - np.min(proj))
            if span < min_feret_px:
                min_feret_px = span
        # Calibrated space
        exc = hull_cal[j, 0] - hull_cal[i, 0]
        eyc = hull_cal[j, 1] - hull_cal[i, 1]
        elenc = math.hypot(exc, eyc)
        if elenc > 1e-12:
            nxc, nyc = -eyc / elenc, exc / elenc
            projc = hull_cal[:, 0] * nxc + hull_cal[:, 1] * nyc
            spanc = float(np.max(projc) - np.min(projc))
            if spanc < min_feret_cal:
                min_feret_cal = spanc

    if not math.isfinite(min_feret_px):
        min_feret_px = 0.0
    if not math.isfinite(min_feret_cal):
        min_feret_cal = 0.0

    return max_feret_px, max_feret_cal, max_pair, min_feret_px, min_feret_cal


def compute_dimensions_and_morphology(
    primary_mask: np.ndarray,
    *,
    calibration: PixelScaleCalibration | None = None,
) -> DimensionalMorphologyResult:
    """Menghitung area mask, area kontur, bbox, Feret, centroid, keliling, dan deskriptor morfologi."""
    cal = calibration or PixelScaleCalibration()
    sx = float(cal.scale_x) if cal.enabled else 1.0
    sy = float(cal.scale_y) if cal.enabled else 1.0
    area_scale = sx * sy

    m = np.asarray(primary_mask, dtype=bool)
    mask_area_px = int(np.count_nonzero(m))
    if mask_area_px == 0:
        return DimensionalMorphologyResult(
            mask_area_px=0,
            mask_area_cal=0.0,
            contour_area_px=0.0,
            contour_area_cal=0.0,
            bbox_xyxy=None,
            bbox_width_px=0,
            bbox_height_px=0,
            bbox_width_cal=0.0,
            bbox_height_cal=0.0,
            max_feret_px=None,
            max_feret_cal=None,
            max_feret_pair=None,
            min_feret_px=None,
            min_feret_cal=None,
            centroid_xy=None,
            perimeter_px=None,
            perimeter_cal=None,
            major_axis_length_px=None,
            minor_axis_length_px=None,
            aspect_ratio=None,
            solidity=None,
            extent=None,
            eccentricity=None,
        )

    ys, xs = np.nonzero(m)
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    bw = x1 - x0
    bh = y1 - y0
    cx = float(np.mean(xs))
    cy = float(np.mean(ys))

    # Kontur & perimeter pada crop mask dengan padding 2 px agar akurat di tepi
    sub = np.pad(m[y0:y1, x0:x1].astype(np.uint8) * 255, pad_width=2, mode="constant", constant_values=0)
    contours, _ = cv2.findContours(sub, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if contours:
        main_cnt = max(contours, key=cv2.contourArea)
        contour_area_px = float(abs(cv2.contourArea(main_cnt)))
        perimeter_px = float(cv2.arcLength(main_cnt, closed=True))
        # Transformasi balik ke koordinat sumber penuh
        cnt_xy = main_cnt.reshape(-1, 2).astype(np.float64)
        cnt_xy[:, 0] += float(x0 - 2)
        cnt_xy[:, 1] += float(y0 - 2)
        # Keliling terkalibrasi (menangani skala anisotropik)
        if cnt_xy.shape[0] >= 2:
            rolled = np.roll(cnt_xy, -1, axis=0)
            seg_dx = (rolled[:, 0] - cnt_xy[:, 0]) * sx
            seg_dy = (rolled[:, 1] - cnt_xy[:, 1]) * sy
            perimeter_cal = float(np.sum(np.hypot(seg_dx, seg_dy)))
        else:
            perimeter_cal = 0.0
    else:
        contour_area_px = float(mask_area_px)
        perimeter_px = 0.0
        perimeter_cal = 0.0
        cnt_xy = np.column_stack([xs.astype(np.float64), ys.astype(np.float64)])

    # Feret diameter dari sudut tepi piksel (±0.5 px) atau pusat kontur agar tepat untuk pita persegi
    # Menambahkan 4 sudut piksel pada piksel kontur memberi batas geometri eksak kotak piksel
    offsets = np.array([[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]], dtype=np.float64)
    corner_pts = (cnt_xy[:, None, :] + offsets[None, :, :]).reshape(-1, 2)
    max_f_px, max_f_cal, max_pair, min_f_px, min_f_cal = _compute_feret_diameters(
        corner_pts,
        scale_x=sx,
        scale_y=sy,
    )

    # Regionprops dari scikit-image (pada crop agar cepat)
    props_list = regionprops(m[y0:y1, x0:x1].astype(np.uint8))
    major_ax: float | None = None
    minor_ax: float | None = None
    aspect: float | None = None
    solidity: float | None = None
    extent: float | None = None
    ecc: float | None = None
    if props_list:
        p = props_list[0]
        major_ax = float(p.axis_major_length)
        minor_ax = float(p.axis_minor_length)
        aspect = float(major_ax / minor_ax) if minor_ax > 1e-9 else None
        solidity = float(p.solidity) if math.isfinite(float(p.solidity)) else None
        extent = float(p.extent) if math.isfinite(float(p.extent)) else None
        ecc = float(p.eccentricity) if math.isfinite(float(p.eccentricity)) else None

    return DimensionalMorphologyResult(
        mask_area_px=mask_area_px,
        mask_area_cal=float(mask_area_px * area_scale),
        contour_area_px=contour_area_px,
        contour_area_cal=float(contour_area_px * area_scale),
        bbox_xyxy=(x0, y0, x1, y1),
        bbox_width_px=bw,
        bbox_height_px=bh,
        bbox_width_cal=float(bw * sx),
        bbox_height_cal=float(bh * sy),
        max_feret_px=max_f_px,
        max_feret_cal=max_f_cal,
        max_feret_pair=max_pair,
        min_feret_px=min_f_px,
        min_feret_cal=min_f_cal,
        centroid_xy=(cx, cy),
        perimeter_px=perimeter_px,
        perimeter_cal=perimeter_cal,
        major_axis_length_px=major_ax,
        minor_axis_length_px=minor_ax,
        aspect_ratio=aspect,
        solidity=solidity,
        extent=extent,
        eccentricity=ecc,
    )
