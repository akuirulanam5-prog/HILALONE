"""Persiapan centerline terurut, audit diskontinuitas, smoothing opsional, dan arc-length resampling."""

from __future__ import annotations

import math
from typing import Sequence

import numpy as np
from scipy.signal import savgol_filter

from hilalone.quantitative.phase3.models import (
    Phase3Config,
    PreparedCenterline,
    SmoothingMode,
)


def prepare_centerline(
    points_img_xy: Sequence[tuple[float, float]],
    config: Phase3Config,
) -> PreparedCenterline:
    """Membersihkan, mengaudit, meresample, dan (opsional) menghaluskan centerline terurut ``P0 -> Pn``.

    Koordinat mentah (``raw_img_xy``) selalu dipertahankan terpisah dari hasil smoothing.
    """
    warnings: list[str] = []
    if not points_img_xy:
        return PreparedCenterline(
            raw_img_xy=(),
            smoothed_img_xy=(),
            work_cart_xy=(),
            arc_s=(),
            total_length=0.0,
            duplicates_removed=0,
            discontinuity_count=0,
            smoothing_applied=config.smoothing_mode,
            warnings=("Centerline kosong.",),
        )

    # 1. Hapus duplikat berurutan & nilai non-finite
    clean: list[tuple[float, float]] = []
    dup_cnt = 0
    for x, y in points_img_xy:
        fx, fy = float(x), float(y)
        if not (math.isfinite(fx) and math.isfinite(fy)):
            dup_cnt += 1
            continue
        if clean and math.hypot(fx - clean[-1][0], fy - clean[-1][1]) < 1e-6:
            dup_cnt += 1
            continue
        clean.append((fx, fy))

    raw_arr = np.asarray(clean, dtype=np.float64)
    n_raw = raw_arr.shape[0]
    if n_raw < 2:
        sx = float(config.calibration.scale_x) if config.calibration.enabled else 1.0
        sy = float(config.calibration.scale_y) if config.calibration.enabled else 1.0
        cart = tuple((float(p[0] * sx), float(-p[1] * sy)) for p in clean)
        return PreparedCenterline(
            raw_img_xy=tuple(clean),
            smoothed_img_xy=tuple(clean),
            work_cart_xy=cart,
            arc_s=(0.0,) * len(clean),
            total_length=0.0,
            duplicates_removed=dup_cnt,
            discontinuity_count=0,
            smoothing_applied=config.smoothing_mode,
            warnings=("Centerline memiliki kurang dari 2 titik valid.",),
        )

    # 2. Audit lonjakan / diskontinuitas
    seg_steps = np.hypot(np.diff(raw_arr[:, 0]), np.diff(raw_arr[:, 1]))
    med_step = float(np.median(seg_steps)) if seg_steps.size > 0 else 1.0
    jump_thr = max(5.0, 4.0 * max(med_step, 1.0))
    disc_cnt = int(np.count_nonzero(seg_steps > jump_thr))
    if disc_cnt > 0:
        warnings.append(
            f"Terdeteksi {disc_cnt} lompatan/diskontinuitas pada centerline (> {jump_thr:.1f} px)."
        )

    # 3. Resampling seragam berdasarkan panjang busur citra (TIDAK menginterpolasi titik palsu saat SmoothingMode.NONE)
    s_raw = np.concatenate([[0.0], np.cumsum(seg_steps)])
    total_img_len = float(s_raw[-1])
    step_px = max(0.5, float(config.resample_step_px))

    if config.smoothing_mode == SmoothingMode.NONE:
        res_x = raw_arr[:, 0].copy()
        res_y = raw_arr[:, 1].copy()
    else:
        n_res = int(max(n_raw if n_raw <= 12 else 12, min(500, round(total_img_len / step_px) + 1)))
        n_res = max(2, n_res)
        s_uni = np.linspace(0.0, total_img_len, n_res)
        res_x = np.interp(s_uni, s_raw, raw_arr[:, 0])
        res_y = np.interp(s_uni, s_raw, raw_arr[:, 1])

    # 4. Penghalusan terkontrol (mempertahankan ujung A dan B agar panjang busur tidak menyusut)
    sm_x, sm_y = res_x.copy(), res_y.copy()
    n_pts = sm_x.size
    if config.smoothing_mode != SmoothingMode.NONE and n_pts >= 7:
        if config.smoothing_mode == SmoothingMode.LIGHT:
            win = min(7, n_pts if n_pts % 2 == 1 else n_pts - 1)
            poly = 2
        elif config.smoothing_mode == SmoothingMode.MODERATE:
            win = min(max(9, int(round(n_pts * 0.08)) | 1), 21, n_pts if n_pts % 2 == 1 else n_pts - 1)
            poly = 3
        else:
            win = int(config.custom_savgol_window)
            if win % 2 == 0:
                win += 1
            win = max(5, min(win, n_pts if n_pts % 2 == 1 else n_pts - 1))
            poly = max(1, min(int(config.custom_savgol_polyorder), win - 2))

        if win >= poly + 2 and win >= 5:
            sm_x = savgol_filter(res_x, window_length=win, polyorder=poly, mode="interp")
            sm_y = savgol_filter(res_y, window_length=win, polyorder=poly, mode="interp")

    # 5. Transformasi ke koordinat Kartesian kerja (y_cart = -y_img) dengan skala (anisotropik didukung)
    sx = float(config.calibration.scale_x) if config.calibration.enabled else 1.0
    sy = float(config.calibration.scale_y) if config.calibration.enabled else 1.0
    work_x = sm_x * sx
    work_y = -sm_y * sy

    work_steps = np.hypot(np.diff(work_x), np.diff(work_y))
    arc_s = np.concatenate([[0.0], np.cumsum(work_steps)])
    total_work_len = float(arc_s[-1])

    return PreparedCenterline(
        raw_img_xy=tuple((float(p[0]), float(p[1])) for p in raw_arr),
        smoothed_img_xy=tuple((float(x), float(y)) for x, y in zip(sm_x, sm_y)),
        work_cart_xy=tuple((float(x), float(y)) for x, y in zip(work_x, work_y)),
        arc_s=tuple(float(v) for v in arc_s),
        total_length=total_work_len,
        duplicates_removed=dup_cnt,
        discontinuity_count=disc_cnt,
        smoothing_applied=config.smoothing_mode,
        warnings=tuple(warnings),
    )
