"""Perhitungan geometri busur, sagitta, rasio Q/S, konsistensi tali busur, dan klasifikasi 180°."""

from __future__ import annotations

import math

import numpy as np

from hilalone.quantitative.phase3.models import (
    IMAGE_PLANE_DISCLAIMER,
    ArcGeometryResult,
    CircleFitResult,
    FitQualityStatus,
    HalfCircleClass,
    Phase3Config,
    Phase3SensitivityRange,
    PreparedCenterline,
)


def compute_arc_geometry(
    prepared: PreparedCenterline,
    circle_fit: CircleFitResult,
    config: Phase3Config,
    *,
    sensitivity_range: Phase3SensitivityRange | None = None,
) -> ArcGeometryResult:
    """Menghitung sudut pusat melalui angle unwrapping centerline terurut dan klasifikasi 180°."""
    warnings: list[str] = []
    xy = np.asarray(prepared.work_cart_xy, dtype=np.float64)
    n = xy.shape[0]

    chord_meas: float | None = (
        float(math.hypot(xy[-1, 0] - xy[0, 0], xy[-1, 1] - xy[0, 1])) if n >= 2 else None
    )
    arc_meas: float | None = float(prepared.total_length) if n >= 2 else None

    if not circle_fit.success or circle_fit.center_work_xy is None or circle_fit.radius is None or n < 3:
        return ArcGeometryResult(
            central_angle_rad=None,
            central_angle_deg=None,
            signed_sweep_deg=None,
            start_angle_rad=None,
            end_angle_rad=None,
            unwrapped_angles_deg=(),
            arc_length_fitted=None,
            arc_length_measured=arc_meas,
            chord_measured=chord_meas,
            chord_theoretical=None,
            chord_consistency_error_pct=None,
            sagitta_fitted=None,
            sagitta_measured=None,
            ratio_q_arc_to_chord=(arc_meas / chord_meas) if (arc_meas and chord_meas and chord_meas > 1e-9) else None,
            ratio_s_sagitta_to_chord=None,
            half_circle_fraction=None,
            delta_from_180_deg=None,
            half_circle_class=HalfCircleClass.INDETERMINATE,
            half_circle_reason="Circle fitting tidak tersedia atau tidak reliabel (kurva hampir lurus / data kurang).",
            disclaimer=IMAGE_PLANE_DISCLAIMER,
            warnings=tuple(warnings),
        )

    xc, yc = circle_fit.center_work_xy
    r_fit = float(circle_fit.radius)

    # 1. Angle unwrapping sepanjang centerline terurut P0 -> Pn (KRUSIAL untuk busur > 180°!)
    phi_raw = np.arctan2(xy[:, 1] - yc, xy[:, 0] - xc)
    phi_unwrapped = np.unwrap(phi_raw)

    start_rad = float(phi_unwrapped[0])
    end_rad = float(phi_unwrapped[-1])
    signed_sweep_rad = end_rad - start_rad
    theta_rad = abs(signed_sweep_rad)
    theta_deg = float(math.degrees(theta_rad))
    signed_sweep_deg = float(math.degrees(signed_sweep_rad))

    # Deteksi non-monotonik / lipatan sudut yang berat
    span_total_deg = float(math.degrees(float(np.max(phi_unwrapped) - np.min(phi_unwrapped))))
    if span_total_deg - theta_deg > 20.0:
        warnings.append(
            f"Progresi sudut centerline tidak sepenuhnya monotonik (rentang {span_total_deg:.1f}° vs selisih ujung {theta_deg:.1f}°)."
        )

    # 2. Panjang busur, tali busur, sagitta, rasio Q dan S
    arc_fitted = float(r_fit * theta_rad)
    chord_theo = float(2.0 * r_fit * math.sin(min(theta_rad, 2.0 * math.pi) / 2.0))
    chord_err_pct: float | None = None
    if chord_meas is not None and chord_meas > 1e-9:
        chord_err_pct = float(100.0 * abs(chord_meas - chord_theo) / chord_meas)
        if chord_err_pct > 15.0:
            warnings.append(
                f"Selisih tali busur terukur ({chord_meas:.2f}) vs teoretis 2R sin(θ/2) ({chord_theo:.2f}) = {chord_err_pct:.1f}%."
            )

    # Sagitta teoretis akurat 0..360°: R * (1 - cos(theta / 2))
    sagitta_fitted = float(r_fit * (1.0 - math.cos(min(theta_rad, 2.0 * math.pi) / 2.0)))

    # Sagitta terukur langsung terhadap garis tali busur (terarah ke sisi tengah busur)
    sagitta_meas: float | None = None
    if chord_meas is not None and chord_meas > 1e-9:
        p0 = xy[0]
        p1 = xy[-1]
        u = (p1 - p0) / chord_meas
        # Normal terhadap tali busur yang mengarah ke titik tengah busur
        mid_pt = xy[n // 2]
        n_vec = np.array([-u[1], u[0]], dtype=np.float64)
        if float(np.dot(mid_pt - p0, n_vec)) < 0:
            n_vec = -n_vec
        projs = np.dot(xy - p0, n_vec)
        sagitta_meas = float(np.max(projs))

    ratio_q = (arc_fitted / chord_meas) if (chord_meas is not None and chord_meas > 1e-9) else None
    ratio_s = (sagitta_fitted / chord_meas) if (chord_meas is not None and chord_meas > 1e-9) else None
    half_frac = float(theta_deg / 180.0)
    delta_180 = float(theta_deg - 180.0)

    # 3. Klasifikasi Setengah Lingkaran (180°) berbasis toleransi + reliabilitas + sensitivitas segmentasi
    tol = max(0.5, float(config.half_circle_tolerance_deg))
    if circle_fit.fit_quality == FitQualityStatus.UNRELIABLE:
        hc_class = HalfCircleClass.INDETERMINATE
        hc_reason = (
            f"Sudut busur terukur {theta_deg:.1f}°, tetapi kualitas circle fitting UNRELIABLE "
            f"(NRMSE={circle_fit.nrmse_chord:.3f} atau busur terlalu pendek)."
            if circle_fit.nrmse_chord is not None
            else "Kualitas circle fitting UNRELIABLE."
        )
    elif (
        sensitivity_range is not None
        and sensitivity_range.angle_min_deg is not None
        and sensitivity_range.angle_max_deg is not None
        and sensitivity_range.straddles_180_deg
        and (sensitivity_range.angle_max_deg - sensitivity_range.angle_min_deg) > 2.0 * tol
    ):
        hc_class = HalfCircleClass.INDETERMINATE
        hc_reason = (
            f"Rentang sensitivitas segmentasi sudut busur [{sensitivity_range.angle_min_deg:.1f}°, "
            f"{sensitivity_range.angle_max_deg:.1f}°] melintasi batas 180° melebihi toleransi ±{tol:.1f}°."
        )
    elif abs(delta_180) <= tol:
        hc_class = HalfCircleClass.APPROXIMATELY_180
        hc_reason = (
            f"Sudut busur bidang citra {theta_deg:.2f}° berada dalam rentang 180° ± {tol:.1f}° "
            f"(Q={ratio_q:.3f}, S={ratio_s:.3f})."
            if (ratio_q is not None and ratio_s is not None)
            else f"Sudut busur bidang citra {theta_deg:.2f}° berada dalam rentang 180° ± {tol:.1f}°."
        )
    elif theta_deg < 180.0 - tol:
        hc_class = HalfCircleClass.LESS_THAN_180
        hc_reason = f"Sudut busur bidang citra {theta_deg:.2f}° < {180.0 - tol:.1f}° (busur minor / kurang dari setengah lingkaran)."
    else:
        hc_class = HalfCircleClass.GREATER_THAN_180
        hc_reason = f"Sudut busur bidang citra {theta_deg:.2f}° > {180.0 + tol:.1f}° (busur mayor / melebihi setengah lingkaran)."

    unwrapped_deg_rel = tuple(float(math.degrees(p - start_rad)) for p in phi_unwrapped)

    return ArcGeometryResult(
        central_angle_rad=float(theta_rad),
        central_angle_deg=theta_deg,
        signed_sweep_deg=signed_sweep_deg,
        start_angle_rad=start_rad,
        end_angle_rad=end_rad,
        unwrapped_angles_deg=unwrapped_deg_rel,
        arc_length_fitted=arc_fitted,
        arc_length_measured=arc_meas,
        chord_measured=chord_meas,
        chord_theoretical=chord_theo,
        chord_consistency_error_pct=chord_err_pct,
        sagitta_fitted=sagitta_fitted,
        sagitta_measured=sagitta_meas,
        ratio_q_arc_to_chord=ratio_q,
        ratio_s_sagitta_to_chord=ratio_s,
        half_circle_fraction=half_frac,
        delta_from_180_deg=delta_180,
        half_circle_class=hc_class,
        half_circle_reason=hc_reason,
        disclaimer=IMAGE_PLANE_DISCLAIMER,
        warnings=tuple(warnings),
    )
