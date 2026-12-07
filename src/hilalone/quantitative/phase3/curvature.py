"""Analisis kelengkungan lokal κ(s), local radius 1/|κ(s)|, dan analisis vektor tangen ujung sabit."""

from __future__ import annotations

import math

import numpy as np
from scipy.signal import savgol_filter

from hilalone.quantitative.phase3.models import (
    CircleFitResult,
    CurvatureResult,
    CurvatureSample,
    EndpointTangentResult,
    Phase3Config,
    PreparedCenterline,
)


def compute_curvature_analysis(
    prepared: PreparedCenterline,
    circle_fit: CircleFitResult,
    config: Phase3Config,
) -> CurvatureResult:
    """Menghitung kelengkungan lokal κ(s) dan local radius 1/|κ(s)| sepanjang arc-length centerline."""
    warnings: list[str] = []
    xy = np.asarray(prepared.work_cart_xy, dtype=np.float64)
    img_xy = prepared.smoothed_img_xy
    s = np.asarray(prepared.arc_s, dtype=np.float64)
    n = xy.shape[0]

    if n < 5 or float(s[-1]) <= 1e-9:
        return CurvatureResult(
            samples=(),
            mean_abs_kappa=None,
            median_abs_kappa=None,
            std_abs_kappa=None,
            mad_abs_kappa=None,
            min_abs_kappa=None,
            max_abs_kappa=None,
            curvature_cv=None,
            median_local_radius=None,
            global_vs_local_kappa_ratio=None,
            integrated_turning_angle_deg=None,
            nearly_straight_fraction=1.0,
            warnings=("Jumlah titik centerline tidak mencukupi untuk analisis kelengkungan lokal.",),
        )

    # Gunakan turunan halus (Savitzky-Golay pada grid arc-length seragam bila n cukup, atau np.gradient)
    ds = float(s[-1]) / float(n - 1)
    # Resample ke grid s benar-benar seragam untuk turunan polinomial stabil
    s_uni = np.linspace(0.0, float(s[-1]), n)
    xu = np.interp(s_uni, s, xy[:, 0])
    yu = np.interp(s_uni, s, xy[:, 1])
    ix_u = np.interp(s_uni, s, np.asarray([p[0] for p in img_xy], dtype=np.float64))
    iy_u = np.interp(s_uni, s, np.asarray([p[1] for p in img_xy], dtype=np.float64))

    if n >= 9:
        win = min(max(7, int(round(n * 0.12)) | 1), 25, n if n % 2 == 1 else n - 1)
        poly = min(3, win - 2)
        dx = savgol_filter(xu, window_length=win, polyorder=poly, deriv=1, delta=ds, mode="interp")
        dy = savgol_filter(yu, window_length=win, polyorder=poly, deriv=1, delta=ds, mode="interp")
        ddx = savgol_filter(xu, window_length=win, polyorder=poly, deriv=2, delta=ds, mode="interp")
        ddy = savgol_filter(yu, window_length=win, polyorder=poly, deriv=2, delta=ds, mode="interp")
    else:
        dx = np.gradient(xu, ds)
        dy = np.gradient(yu, ds)
        ddx = np.gradient(dx, ds)
        ddy = np.gradient(dy, ds)

    speed = np.hypot(dx, dy)
    denom = np.maximum(speed ** 3, 1e-18)
    signed_kappa = (dx * ddy - dy * ddx) / denom
    abs_kappa = np.abs(signed_kappa)

    eps = max(1e-8, float(config.straight_kappa_eps))
    total_s = float(s_uni[-1])
    samples: list[CurvatureSample] = []
    straight_cnt = 0
    for i in range(n):
        ak = float(abs_kappa[i])
        is_str = (not math.isfinite(ak)) or (ak <= eps)
        if is_str:
            straight_cnt += 1
            loc_r: float | None = None
        else:
            loc_r = float(1.0 / ak)
        samples.append(
            CurvatureSample(
                index=i,
                arc_s=float(s_uni[i]),
                arc_fraction=float(s_uni[i] / total_s) if total_s > 0 else 0.0,
                img_xy=(float(ix_u[i]), float(iy_u[i])),
                signed_kappa=float(signed_kappa[i]) if math.isfinite(float(signed_kappa[i])) else 0.0,
                abs_kappa=ak if math.isfinite(ak) else 0.0,
                local_radius=loc_r,
                is_nearly_straight=is_str,
            )
        )

    # Buang 5% tepi pada ringkasan statistik bila n >= 20 agar efek tepi turunan tidak mendistorsi
    trim = max(0, int(round(n * 0.05))) if n >= 20 else 0
    core = abs_kappa[trim : n - trim] if (n - 2 * trim) >= 3 else abs_kappa
    core = core[np.isfinite(core)]

    mean_k = float(np.mean(core)) if core.size > 0 else None
    med_k = float(np.median(core)) if core.size > 0 else None
    std_k = float(np.std(core, ddof=1)) if core.size > 1 else 0.0
    mad_k = float(1.4826 * np.median(np.abs(core - med_k))) if (core.size > 0 and med_k is not None) else None
    min_k = float(np.min(core)) if core.size > 0 else None
    max_k = float(np.max(core)) if core.size > 0 else None
    cv_k = float(std_k / mean_k) if (mean_k is not None and mean_k > eps and std_k is not None) else None

    valid_r = [sm.local_radius for sm in samples[trim : n - trim] if sm.local_radius is not None]
    med_loc_r = float(np.median(valid_r)) if valid_r else None

    g_vs_l: float | None = None
    if circle_fit.global_curvature is not None and med_k is not None and med_k > eps:
        g_vs_l = float(circle_fit.global_curvature / med_k)

    # Integral kelengkungan bertanda: ∫ κ(s) ds = sudut belok total (dalam derajat)
    _trapz = getattr(np, "trapezoid", None) or getattr(np, "trapz")
    int_turn_rad = abs(float(_trapz(signed_kappa, s_uni)))
    int_turn_deg = float(math.degrees(int_turn_rad))

    straight_frac = float(straight_cnt / max(1, n))
    if straight_frac > 0.5:
        warnings.append(
            f"{straight_frac * 100.0:.0f}% titik centerline hampir lurus (|κ| ≤ {eps:.1e}); local radius tidak didefinisikan pada titik tersebut."
        )
    if cv_k is not None and cv_k > 0.45:
        warnings.append(
            f"Variasi kelengkungan lokal tinggi (CV={cv_k:.2f}); kurva menyimpang dari kelengkungan konstan (non-sirkular)."
        )

    return CurvatureResult(
        samples=tuple(samples),
        mean_abs_kappa=mean_k,
        median_abs_kappa=med_k,
        std_abs_kappa=std_k,
        mad_abs_kappa=mad_k,
        min_abs_kappa=min_k,
        max_abs_kappa=max_k,
        curvature_cv=cv_k,
        median_local_radius=med_loc_r,
        global_vs_local_kappa_ratio=g_vs_l,
        integrated_turning_angle_deg=int_turn_deg,
        nearly_straight_fraction=straight_frac,
        warnings=tuple(warnings),
    )


def _fit_local_tangent(pts: np.ndarray, *, at_end: bool) -> tuple[float, float] | None:
    """Mengestimasi vektor tangen satuan ujung dengan regresi kuadratik/linear lokal terarah."""
    k = pts.shape[0]
    if k < 2:
        return None
    steps = np.hypot(np.diff(pts[:, 0]), np.diff(pts[:, 1]))
    s = np.concatenate([[0.0], np.cumsum(steps)])
    if float(s[-1]) <= 1e-12:
        return None
    deg = 2 if k >= 5 else 1
    px = np.polyfit(s, pts[:, 0], deg)
    py = np.polyfit(s, pts[:, 1], deg)
    s_eval = float(s[-1]) if at_end else 0.0
    if deg == 2:
        tx = 2.0 * px[0] * s_eval + px[1]
        ty = 2.0 * py[0] * s_eval + py[1]
    else:
        tx = px[0]
        ty = py[0]
    norm = math.hypot(float(tx), float(ty))
    if norm <= 1e-12:
        return None
    return (float(tx / norm), float(ty / norm))


def compute_endpoint_tangents(
    prepared: PreparedCenterline,
    config: Phase3Config,
) -> EndpointTangentResult:
    """Menghitung vektor tangen lokal di Endpoint A dan Endpoint B serta selisih arahnya."""
    xy = np.asarray(prepared.work_cart_xy, dtype=np.float64)
    n = xy.shape[0]
    if n < 4:
        return EndpointTangentResult(
            tangent_a_cart=None,
            tangent_b_cart=None,
            tangent_a_img=None,
            tangent_b_img=None,
            angle_a_deg=None,
            angle_b_deg=None,
            tangent_direction_diff_deg=None,
            window_points_used=0,
        )

    win = max(4, min(25, int(round(n * float(config.tangent_window_fraction)))))
    win = min(win, max(4, n // 2))

    ta = _fit_local_tangent(xy[:win], at_end=False)
    tb = _fit_local_tangent(xy[n - win :], at_end=True)

    if ta is None or tb is None:
        return EndpointTangentResult(
            tangent_a_cart=ta,
            tangent_b_cart=tb,
            tangent_a_img=(ta[0], -ta[1]) if ta else None,
            tangent_b_img=(tb[0], -tb[1]) if tb else None,
            angle_a_deg=None,
            angle_b_deg=None,
            tangent_direction_diff_deg=None,
            window_points_used=win,
        )

    ang_a = float(math.degrees(math.atan2(ta[1], ta[0])))
    ang_b = float(math.degrees(math.atan2(tb[1], tb[0])))
    dot = max(-1.0, min(1.0, ta[0] * tb[0] + ta[1] * tb[1]))
    diff_deg = float(math.degrees(math.acos(dot)))

    return EndpointTangentResult(
        tangent_a_cart=ta,
        tangent_b_cart=tb,
        tangent_a_img=(ta[0], -ta[1]),
        tangent_b_img=(tb[0], -tb[1]),
        angle_a_deg=ang_a,
        angle_b_deg=ang_b,
        tangent_direction_diff_deg=diff_deg,
        window_points_used=win,
    )
