"""Circular Arc Fitting: inisialisasi aljabar Taubin/Kåsa + nonlinear geometric least squares."""

from __future__ import annotations

import math

import numpy as np
from scipy.optimize import least_squares

from hilalone.quantitative.phase3.models import (
    CircleFitResult,
    FitQualityStatus,
    Phase3Config,
    PreparedCenterline,
)


def _taubin_circle_init(xy: np.ndarray) -> tuple[float, float, float, str] | None:
    """Inisialisasi aljabar Taubin (stabil pada busur pendek dibandingkan Kåsa biasa)."""
    n = xy.shape[0]
    if n < 3:
        return None
    mx, my = float(np.mean(xy[:, 0])), float(np.mean(xy[:, 1]))
    x = xy[:, 0] - mx
    y = xy[:, 1] - my
    z = x * x + y * y

    z_mean = float(np.mean(z))
    if z_mean <= 1e-18:
        return None

    mxx = float(np.mean(x * x))
    myy = float(np.mean(y * y))
    mxy = float(np.mean(x * y))
    mxz = float(np.mean(x * (z - z_mean)))
    myz = float(np.mean(y * (z - z_mean)))
    mzz = float(np.mean((z - z_mean) ** 2))

    cov_xy = mxx * myy - mxy * mxy
    var_z = mzz
    if abs(cov_xy) <= 1e-18:
        return None

    # Iterasi Newton cepat untuk polinomial karakteristik Taubin
    a2 = 4.0 * cov_xy - 3.0 * z_mean * z_mean - mzz
    a1 = var_z * z_mean + 4.0 * cov_xy * z_mean - mxz * mxz - myz * myz
    a0 = mxz * (mxz * myy - myz * mxy) + myz * (myz * mxx - mxz * mxy) - var_z * cov_xy
    a22 = a2 + a2

    eta = 0.0
    y_new = a0
    for _ in range(25):
        dy = a1 + eta * (a22 + 16.0 * eta * eta)
        if abs(dy) <= 1e-18:
            break
        eta_next = eta - y_new / dy
        if not math.isfinite(eta_next):
            break
        if abs(eta_next - eta) <= 1e-12:
            eta = eta_next
            break
        eta = eta_next
        y_new = a0 + eta * (a1 + eta * (a2 + 4.0 * eta * eta))

    det = eta * eta - eta * z_mean + cov_xy
    if abs(det) <= 1e-18:
        return None

    xc_rel = (mxz * (myy - eta) - myz * mxy) / (2.0 * det)
    yc_rel = (myz * (mxx - eta) - mxz * mxy) / (2.0 * det)
    r2 = xc_rel * xc_rel + yc_rel * yc_rel + z_mean + 2.0 * eta
    if not (math.isfinite(xc_rel) and math.isfinite(yc_rel) and math.isfinite(r2) and r2 > 0):
        return None
    return (xc_rel + mx, yc_rel + my, math.sqrt(r2), "Taubin")


def _kasa_circle_init(xy: np.ndarray) -> tuple[float, float, float, str] | None:
    """Inisialisasi aljabar Kåsa sebagai fallback bila Taubin degenerasi."""
    n = xy.shape[0]
    if n < 3:
        return None
    mx, my = float(np.mean(xy[:, 0])), float(np.mean(xy[:, 1]))
    x = xy[:, 0] - mx
    y = xy[:, 1] - my
    a_mat = np.column_stack([2.0 * x, 2.0 * y, np.ones(n, dtype=np.float64)])
    b_vec = x * x + y * y
    sol, _, rank, _ = np.linalg.lstsq(a_mat, b_vec, rcond=None)
    if rank < 3 or not np.all(np.isfinite(sol)):
        return None
    xc_rel, yc_rel, c_val = float(sol[0]), float(sol[1]), float(sol[2])
    r2 = c_val + xc_rel * xc_rel + yc_rel * yc_rel
    if r2 <= 0 or not math.isfinite(r2):
        return None
    return (xc_rel + mx, yc_rel + my, math.sqrt(r2), "Kasa")


def _check_collinearity(xy: np.ndarray) -> tuple[bool, float]:
    """Memeriksa apakah titik hampir kolinear (kurva lurus) via rasio nilai singular."""
    if xy.shape[0] < 3:
        return True, 0.0
    centered = xy - np.mean(xy, axis=0)
    _, s_vals, _ = np.linalg.svd(centered, full_matrices=False)
    if s_vals.size < 2 or s_vals[0] <= 1e-12:
        return True, 0.0
    ratio = float(s_vals[1] / s_vals[0])
    return ratio < 1e-3, ratio


def fit_circular_arc(
    prepared: PreparedCenterline,
    config: Phase3Config,
) -> CircleFitResult:
    """Melakukan Circular Arc Fitting geometris (Taubin/Kåsa + nonlinear least_squares)."""
    warnings: list[str] = []
    xy = np.asarray(prepared.work_cart_xy, dtype=np.float64)
    n = xy.shape[0]
    sx = float(config.calibration.scale_x) if config.calibration.enabled else 1.0
    sy = float(config.calibration.scale_y) if config.calibration.enabled else 1.0

    def _fail(reason: str, *, nearly_straight: bool = False) -> CircleFitResult:
        return CircleFitResult(
            success=False,
            center_work_xy=None,
            center_img_xy=None,
            radius=None,
            radius_px=None,
            global_curvature=None,
            loss_used=config.robust_loss,
            init_method="NONE",
            residuals_signed=(),
            mean_signed_residual=None,
            median_abs_residual=None,
            std_residual=None,
            rmse=None,
            max_abs_residual=None,
            p95_abs_residual=None,
            nrmse_chord=None,
            nrmse_radius=None,
            fit_quality=FitQualityStatus.UNRELIABLE,
            is_nearly_straight=nearly_straight,
            warnings=(reason,),
        )

    if n < 5:
        return _fail(f"Jumlah titik centerline terlalu sedikit untuk circle fitting ({n} < 5).")

    chord = float(math.hypot(xy[-1, 0] - xy[0, 0], xy[-1, 1] - xy[0, 1]))
    span_scale = max(chord, float(prepared.total_length), 1.0)

    is_straight, sv_ratio = _check_collinearity(xy)
    if is_straight:
        return _fail(
            f"Kurva hampir lurus (rasio singular {sv_ratio:.2e}); jari-jari kelengkungan mendekati tak hingga dan tidak stabil.",
            nearly_straight=True,
        )

    init = _taubin_circle_init(xy)
    if init is None:
        init = _kasa_circle_init(xy)
    if init is None:
        return _fail("Inisialisasi aljabar lingkaran (Taubin & Kåsa) gagal konvergen.", nearly_straight=True)

    xc0, yc0, r0, init_name = init
    if r0 > 500.0 * span_scale:
        return _fail(
            f"Jari-jari inisial terlalu besar relatif terhadap panjang busur (R/L = {r0 / span_scale:.1f}); kurva hampir lurus.",
            nearly_straight=True,
        )

    # Penyempurnaan nonlinear geometris langsung pada jarak radial r_i = ||P_i - C|| - R
    def _res(params: np.ndarray) -> np.ndarray:
        xc, yc, r = params[0], params[1], params[2]
        return np.hypot(xy[:, 0] - xc, xy[:, 1] - yc) - r

    def _jac(params: np.ndarray) -> np.ndarray:
        xc, yc, _r = params[0], params[1], params[2]
        dx = xy[:, 0] - xc
        dy = xy[:, 1] - yc
        dist = np.maximum(np.hypot(dx, dy), 1e-12)
        j = np.empty((n, 3), dtype=np.float64)
        j[:, 0] = -dx / dist
        j[:, 1] = -dy / dist
        j[:, 2] = -1.0
        return j

    # Skala f_scale adaptif terhadap unit kerja (kalibrasi)
    f_scale = max(1e-6, float(config.robust_f_scale) * math.sqrt(sx * sy))
    max_r_bound = max(1e5, 1000.0 * span_scale)
    center_bound = max(1e5, 1000.0 * span_scale)
    mx, my = float(np.mean(xy[:, 0])), float(np.mean(xy[:, 1]))

    try:
        opt = least_squares(
            _res,
            x0=np.array([xc0, yc0, max(r0, 1e-3)], dtype=np.float64),
            jac=_jac,
            bounds=(
                [mx - center_bound, my - center_bound, 1e-3],
                [mx + center_bound, my + center_bound, max_r_bound],
            ),
            loss=config.robust_loss.value,
            f_scale=f_scale,
            max_nfev=300,
        )
        xc, yc, r_fit = float(opt.x[0]), float(opt.x[1]), float(opt.x[2])
        if not (math.isfinite(xc) and math.isfinite(yc) and math.isfinite(r_fit) and r_fit > 0):
            raise ValueError("Non-finite nonlinear result")
    except Exception:
        xc, yc, r_fit = xc0, yc0, r0
        warnings.append("Penyempurnaan nonlinear gagal; menggunakan estimasi aljabar awal.")

    if r_fit > 250.0 * span_scale:
        return _fail(
            f"Hasil circle fitting hampir lurus (R = {r_fit:.1f} >> panjang busur {span_scale:.1f}); model lingkaran tidak reliabel.",
            nearly_straight=True,
        )

    # Residual radial
    res_signed = np.hypot(xy[:, 0] - xc, xy[:, 1] - yc) - r_fit
    abs_res = np.abs(res_signed)
    mean_signed = float(np.mean(res_signed))
    med_abs = float(np.median(abs_res))
    std_res = float(np.std(res_signed, ddof=1)) if n > 1 else 0.0
    rmse = float(math.sqrt(float(np.mean(res_signed * res_signed))))
    max_abs = float(np.max(abs_res))
    p95_abs = float(np.percentile(abs_res, 95.0))

    denom_chord = max(chord, float(prepared.total_length) * 0.25, 1e-9)
    nrmse_chord = float(rmse / denom_chord)
    nrmse_radius = float(rmse / r_fit) if r_fit > 1e-9 else None

    # Estimasi sudut busur awal untuk cek short-arc instability
    phi = np.unwrap(np.arctan2(xy[:, 1] - yc, xy[:, 0] - xc))
    sweep_deg = float(math.degrees(abs(phi[-1] - phi[0])))

    if sweep_deg < config.short_arc_unreliable_deg:
        quality = FitQualityStatus.UNRELIABLE
        warnings.append(
            f"Busur sangat pendek ({sweep_deg:.1f}° < {config.short_arc_unreliable_deg:.0f}°); "
            f"estimasi pusat dan jari-jari lingkaran secara matematis tidak stabil (ill-conditioned)."
        )
    else:
        if nrmse_chord <= 0.015 and (p95_abs / max(r_fit, 1e-9)) <= 0.05:
            quality = FitQualityStatus.EXCELLENT
        elif nrmse_chord <= 0.035:
            quality = FitQualityStatus.GOOD
        elif nrmse_chord <= 0.075:
            quality = FitQualityStatus.ACCEPTABLE
        elif nrmse_chord <= 0.15:
            quality = FitQualityStatus.POOR
        else:
            quality = FitQualityStatus.UNRELIABLE

        if sweep_deg < config.short_arc_warning_deg:
            warnings.append(
                f"Busur pendek ({sweep_deg:.1f}° < {config.short_arc_warning_deg:.0f}°); "
                f"ketidakpastian jari-jari dan pusat lingkaran meningkat."
            )
            if quality in (FitQualityStatus.EXCELLENT, FitQualityStatus.GOOD):
                quality = FitQualityStatus.ACCEPTABLE

    center_img = (float(xc / sx), float(-yc / sy))
    radius_px = float(r_fit / math.sqrt(sx * sy))

    return CircleFitResult(
        success=True,
        center_work_xy=(xc, yc),
        center_img_xy=center_img,
        radius=r_fit,
        radius_px=radius_px,
        global_curvature=float(1.0 / r_fit),
        loss_used=config.robust_loss,
        init_method=init_name,
        residuals_signed=tuple(float(v) for v in res_signed),
        mean_signed_residual=mean_signed,
        median_abs_residual=med_abs,
        std_residual=std_res,
        rmse=rmse,
        max_abs_residual=max_abs,
        p95_abs_residual=p95_abs,
        nrmse_chord=nrmse_chord,
        nrmse_radius=nrmse_radius,
        fit_quality=quality,
        is_nearly_straight=False,
        warnings=tuple(warnings),
    )
