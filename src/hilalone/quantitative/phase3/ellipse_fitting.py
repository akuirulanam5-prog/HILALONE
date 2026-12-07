"""Ellipse Fitting & perbandingan model Circle (3 param) vs Ellipse (5 param) secara statistik."""

from __future__ import annotations

import math

import cv2
import numpy as np

from hilalone.quantitative.phase3.models import (
    CircleFitResult,
    EllipseFitResult,
    ModelSuitability,
    Phase3Config,
    PreparedCenterline,
)


def _point_to_ellipse_distances(
    xy: np.ndarray,
    cx: float,
    cy: float,
    a: float,
    b: float,
    angle_rad: float,
) -> np.ndarray:
    """Menghitung jarak geometris setiap titik ke elips melalui proyeksi parametrik rapat + Newton."""
    cos_t = math.cos(-angle_rad)
    sin_t = math.sin(-angle_rad)
    dx = xy[:, 0] - cx
    dy = xy[:, 1] - cy
    lx = dx * cos_t - dy * sin_t
    ly = dx * sin_t + dy * cos_t

    # Inisialisasi sudut t menggunakan sudut eksentrik
    t = np.arctan2(ly * a, lx * b)
    # 6 iterasi Newton pada fungsi f(t) = (a cos t - lx)(-a sin t) + (b sin t - ly)(b cos t) = 0
    for _ in range(6):
        ct = np.cos(t)
        st = np.sin(t)
        ex = a * ct - lx
        ey = b * st - ly
        f = -a * st * ex + b * ct * ey
        df = -a * ct * ex + (a * st) ** 2 - b * st * ey + (b * ct) ** 2
        step = np.where(np.abs(df) > 1e-12, f / df, 0.0)
        t = t - np.clip(step, -0.5, 0.5)

    px = a * np.cos(t)
    py = b * np.sin(t)
    return np.hypot(lx - px, ly - py)


def fit_ellipse_and_compare(
    prepared: PreparedCenterline,
    circle_fit: CircleFitResult,
    config: Phase3Config,
    *,
    central_angle_deg: float | None = None,
) -> EllipseFitResult:
    """Melakukan ellipse fitting pada centerline dan membandingkannya dengan circle fitting."""
    warnings: list[str] = []
    xy = np.asarray(prepared.work_cart_xy, dtype=np.float64)
    n = xy.shape[0]
    sx = float(config.calibration.scale_x) if config.calibration.enabled else 1.0
    sy = float(config.calibration.scale_y) if config.calibration.enabled else 1.0

    def _na(reason: str) -> EllipseFitResult:
        return EllipseFitResult(
            success=False,
            center_img_xy=None,
            semi_major_a=None,
            semi_minor_b=None,
            angle_deg=None,
            eccentricity=None,
            axis_ratio_b_over_a=None,
            rmse=None,
            max_abs_residual=None,
            circle_rmse=circle_fit.rmse,
            rmse_improvement_pct=None,
            delta_bic=None,
            suitability=ModelSuitability.NOT_AVAILABLE,
            recommendation=reason,
            warnings=tuple(warnings),
        )

    if n < 6 or circle_fit.is_nearly_straight:
        return _na("Ellipse fitting tidak tersedia (titik terlalu sedikit atau kurva hampir lurus).")

    # OpenCV fitEllipse pada koordinat terpusat float32 untuk akurasi numerik baik
    mean_xy = np.mean(xy, axis=0)
    centered = (xy - mean_xy).astype(np.float32)
    try:
        (ec_x, ec_y), (d1, d2), ang_deg = cv2.fitEllipseAMS(centered.reshape(-1, 1, 2))
    except Exception:
        try:
            (ec_x, ec_y), (d1, d2), ang_deg = cv2.fitEllipse(centered.reshape(-1, 1, 2))
        except Exception as exc:
            return _na(f"Ellipse fitting gagal: {exc}")

    if not all(math.isfinite(v) for v in (ec_x, ec_y, d1, d2, ang_deg)) or d1 <= 1e-6 or d2 <= 1e-6:
        return _na("Parameter elips hasil fitting tidak valid atau degenerasi.")

    # Pastikan semi_major_a >= semi_minor_b
    if d1 >= d2:
        a = 0.5 * float(d1)
        b = 0.5 * float(d2)
        rot_deg = float(ang_deg)
    else:
        a = 0.5 * float(d2)
        b = 0.5 * float(d1)
        rot_deg = float(ang_deg + 90.0)

    # Guard elips terlalu ekstrem / degenerasi
    span = max(float(prepared.total_length), 1.0)
    if a > 300.0 * span or (b / a) < 0.05:
        return _na("Hasil ellipse fitting degenerasi (rasio sumbu terlalu ekstrem).")

    cx = float(ec_x + mean_xy[0])
    cy = float(ec_y + mean_xy[1])
    ecc = float(math.sqrt(max(0.0, 1.0 - (b / a) ** 2)))
    axis_ratio = float(b / a)

    dists = _point_to_ellipse_distances(xy, cx, cy, a, b, math.radians(rot_deg))
    e_rmse = float(math.sqrt(float(np.mean(dists * dists))))
    e_max = float(np.max(dists))

    c_rmse = circle_fit.rmse
    imp_pct: float | None = None
    delta_bic: float | None = None

    # Evaluasi perbandingan model (mempertimbangkan 5 parameter elips vs 3 parameter lingkaran)
    if c_rmse is None or not circle_fit.success:
        suitability = ModelSuitability.ELLIPSE_BETTER_FIT
        rec = "Circle fitting gagal; model elips memberikan pendekatan kurva alternatif."
    elif central_angle_deg is not None and central_angle_deg < 90.0:
        imp_pct = float(100.0 * (c_rmse - e_rmse) / max(c_rmse, 1e-12))
        suitability = ModelSuitability.INCONCLUSIVE_SHORT_ARC
        rec = (
            f"Busur terlalu pendek ({central_angle_deg:.1f}° < 90°) untuk membedakan elips vs lingkaran "
            f"secara konklusif (elips 5 parameter rentan overfit pada busur pendek)."
        )
        warnings.append(rec)
    else:
        imp_pct = float(100.0 * (c_rmse - e_rmse) / max(c_rmse, 1e-12))
        # BIC proxy: n * ln(MSE) + k * ln(n); k_ellipse = 5, k_circle = 3
        c_mse = max(c_rmse * c_rmse, 1e-12)
        e_mse = max(e_rmse * e_rmse, 1e-12)
        delta_bic = float(n * math.log(e_mse / c_mse) + (5 - 3) * math.log(max(n, 2)))

        if e_rmse < c_rmse * 0.75 and (c_rmse - e_rmse) > 0.25 and delta_bic < -6.0 and ecc >= 0.25:
            suitability = ModelSuitability.ELLIPSE_BETTER_FIT
            rec = (
                f"Model Elips cocok lebih baik (RMSE turun {imp_pct:.1f}%, ΔBIC={delta_bic:.1f}, "
                f"eksentrisitas={ecc:.3f}); kemungkinan ada distorsi optik/proyeksi atau kelengkungan non-sirkular."
            )
        elif abs(imp_pct) <= 15.0 or (c_rmse - e_rmse) <= 0.25 or ecc < 0.20:
            suitability = ModelSuitability.CIRCLE_PREFERRED
            rec = (
                f"Model Lingkaran lebih dianjurkan (lebih sederhana 3 vs 5 parameter; selisih RMSE hanya {imp_pct:.1f}%, "
                f"rasio sumbu b/a={axis_ratio:.3f})."
            )
        else:
            suitability = ModelSuitability.COMPARABLE
            rec = (
                f"Performa Lingkaran dan Elips sebanding (selisih RMSE {imp_pct:.1f}%, ΔBIC={delta_bic:.1f})."
            )

    center_img = (float(cx / sx), float(-cy / sy))
    return EllipseFitResult(
        success=True,
        center_img_xy=center_img,
        semi_major_a=a,
        semi_minor_b=b,
        angle_deg=rot_deg % 180.0,
        eccentricity=ecc,
        axis_ratio_b_over_a=axis_ratio,
        rmse=e_rmse,
        max_abs_residual=e_max,
        circle_rmse=c_rmse,
        rmse_improvement_pct=imp_pct,
        delta_bic=delta_bic,
        suitability=suitability,
        recommendation=rec,
        warnings=tuple(warnings),
    )
