"""Unit tests komprehensif untuk Phase 3 — Geometrical & Curvature Characterization (G21 Tests A–L)."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from hilalone.quantitative.phase3 import (
    FitQualityStatus,
    HalfCircleClass,
    ModelSuitability,
    Phase3Config,
    RobustLossType,
    SmoothingMode,
    export_curvature_profile_csv,
    export_geometry_csv,
    export_geometry_json,
    export_geometry_overlay_png,
    export_geometry_svg,
    export_residuals_and_angles_csv,
    run_phase3_analysis,
)


def _sample_circle_arc_img(
    center_img: tuple[float, float],
    radius: float,
    start_deg: float,
    span_deg: float,
    n: int = 160,
    noise_std: float = 0.0,
    seed: int = 0,
) -> list[tuple[float, float]]:
    """Menghasilkan titik centerline busur lingkaran terurut dalam koordinat citra (y ke bawah)."""
    angles = np.radians(np.linspace(start_deg, start_deg + span_deg, n))
    xs = center_img[0] + radius * np.cos(angles)
    ys = center_img[1] - radius * np.sin(angles)  # y_cart = -y_img
    if noise_std > 0:
        rng = np.random.default_rng(seed)
        xs = xs + rng.normal(0.0, noise_std, size=n)
        ys = ys + rng.normal(0.0, noise_std, size=n)
    return [(float(x), float(y)) for x, y in zip(xs, ys)]


@pytest.mark.parametrize("angle_deg", [90.0, 150.0])
def test_p3_a_minor_circular_arc_less_than_180(angle_deg: float) -> None:
    """Test A: Busur lingkaran minor (90° dan 150°) -> R, sudut, sagitta, chord akurat & LESS THAN 180°."""
    r_true = 120.0
    pts = _sample_circle_arc_img((250.0, 250.0), r_true, start_deg=-angle_deg / 2.0, span_deg=angle_deg, n=180)
    res = run_phase3_analysis(pts, config=Phase3Config(smoothing_mode=SmoothingMode.NONE))

    assert res.circle_fit.success
    assert res.circle_fit.fit_quality == FitQualityStatus.EXCELLENT
    assert res.circle_fit.radius == pytest.approx(r_true, abs=0.05)
    assert res.arc_geometry.central_angle_deg == pytest.approx(angle_deg, abs=0.1)
    assert res.arc_geometry.half_circle_class == HalfCircleClass.LESS_THAN_180
    expected_sagitta = r_true * (1.0 - math.cos(math.radians(angle_deg) / 2.0))
    assert res.arc_geometry.sagitta_fitted == pytest.approx(expected_sagitta, abs=0.1)
    assert res.arc_geometry.chord_consistency_error_pct == pytest.approx(0.0, abs=0.1)


def test_p3_b_exact_180_semicircle() -> None:
    """Test B: Setengah lingkaran tepat 180° -> APPROXIMATELY 180°, Q ≈ π/2, S ≈ 0.5, tangen diff ≈ 180°."""
    r_true = 100.0
    pts = _sample_circle_arc_img((200.0, 200.0), r_true, start_deg=-90.0, span_deg=180.0, n=200)
    res = run_phase3_analysis(pts, config=Phase3Config(smoothing_mode=SmoothingMode.NONE))

    assert res.circle_fit.radius == pytest.approx(r_true, abs=0.05)
    assert res.arc_geometry.central_angle_deg == pytest.approx(180.0, abs=0.1)
    assert res.arc_geometry.half_circle_class == HalfCircleClass.APPROXIMATELY_180
    assert res.arc_geometry.ratio_q_arc_to_chord == pytest.approx(math.pi / 2.0, abs=0.01)
    assert res.arc_geometry.ratio_s_sagitta_to_chord == pytest.approx(0.5, abs=0.01)
    assert res.tangents.tangent_direction_diff_deg == pytest.approx(180.0, abs=2.0)


@pytest.mark.parametrize("angle_deg", [210.0, 240.0, 270.0])
def test_p3_c_major_arc_greater_than_180_no_folding(angle_deg: float) -> None:
    """Test C: Busur mayor >180° (210°, 240°, 270°) TIDAK boleh terlipat ke <180°!"""
    r_true = 110.0
    pts = _sample_circle_arc_img((220.0, 220.0), r_true, start_deg=-angle_deg / 2.0, span_deg=angle_deg, n=220)
    res = run_phase3_analysis(pts, config=Phase3Config(smoothing_mode=SmoothingMode.NONE))

    assert res.circle_fit.radius == pytest.approx(r_true, abs=0.1)
    assert res.arc_geometry.central_angle_deg == pytest.approx(angle_deg, abs=0.2)
    assert res.arc_geometry.half_circle_class == HalfCircleClass.GREATER_THAN_180
    # Sagitta busur mayor harus > R
    assert res.arc_geometry.sagitta_fitted is not None and res.arc_geometry.sagitta_fitted > r_true


def test_p3_d_rotation_and_reflection_invariance() -> None:
    """Test D: Invariansi sudut, radius, sagitta, dan klasifikasi terhadap rotasi & refleksi."""
    pts0 = _sample_circle_arc_img((200.0, 200.0), 95.0, start_deg=-80.0, span_deg=200.0, n=180)
    variants = [
        pts0,
        [(-y, x) for x, y in pts0],  # rot 90
        [(-x, -y) for x, y in pts0],  # rot 180
        [(y, -x) for x, y in pts0],  # rot 270
        [(-x, y) for x, y in pts0],  # flip H
        [(x, -y) for x, y in pts0],  # flip V
    ]
    radii, angles, classes = [], [], []
    for v in variants:
        r = run_phase3_analysis(v, config=Phase3Config(smoothing_mode=SmoothingMode.NONE))
        assert r.circle_fit.radius and r.arc_geometry.central_angle_deg
        radii.append(r.circle_fit.radius)
        angles.append(r.arc_geometry.central_angle_deg)
        classes.append(r.arc_geometry.half_circle_class)

    assert max(radii) - min(radii) < 0.2
    assert max(angles) - min(angles) < 0.2
    assert all(c == HalfCircleClass.GREATER_THAN_180 for c in classes)


def test_p3_ef_noisy_arc_and_outlier_robustness() -> None:
    """Test E & F: Ketahanan Soft-L1 / Huber dibanding Linear terhadap outlier ekstrem pada centerline."""
    r_true = 100.0
    pts = _sample_circle_arc_img((200.0, 200.0), r_true, start_deg=-75.0, span_deg=150.0, n=160, noise_std=0.6, seed=7)
    # Tambahkan 5 outlier parah (+25 px keluar radial)
    pts_out = list(pts)
    for idx in (30, 60, 90, 110, 130):
        pts_out[idx] = (pts_out[idx][0] + 25.0, pts_out[idx][1] - 20.0)

    r_lin = run_phase3_analysis(
        pts_out,
        config=Phase3Config(smoothing_mode=SmoothingMode.NONE, robust_loss=RobustLossType.LINEAR),
    )
    r_soft = run_phase3_analysis(
        pts_out,
        config=Phase3Config(smoothing_mode=SmoothingMode.NONE, robust_loss=RobustLossType.SOFT_L1),
    )
    assert r_lin.circle_fit.radius and r_soft.circle_fit.radius
    err_lin = abs(r_lin.circle_fit.radius - r_true)
    err_soft = abs(r_soft.circle_fit.radius - r_true)
    assert err_soft < err_lin
    assert err_soft < 2.0


def test_p3_g_elliptical_arc_and_model_comparison() -> None:
    """Test G: Busur elips (a=140, b=80) -> model elips terdeteksi lebih baik daripada lingkaran."""
    a, b = 140.0, 80.0
    ts = np.radians(np.linspace(-95.0, 95.0, 180))
    pts = [(250.0 + a * math.cos(t), 250.0 - b * math.sin(t)) for t in ts]
    res = run_phase3_analysis(pts, config=Phase3Config(smoothing_mode=SmoothingMode.NONE))

    assert res.ellipse_fit.success
    assert res.ellipse_fit.semi_major_a == pytest.approx(a, abs=1.5)
    assert res.ellipse_fit.semi_minor_b == pytest.approx(b, abs=1.5)
    assert res.ellipse_fit.suitability == ModelSuitability.ELLIPSE_BETTER_FIT
    assert (res.ellipse_fit.rmse or 99.0) < (res.circle_fit.rmse or 0.0) * 0.2


def test_p3_h_variable_curvature_curve() -> None:
    """Test H: Kurva dengan kelengkungan berubah (spiral/parabola) -> CV kelengkungan lokal tinggi."""
    # Spiral Archimedes r(theta) = 50 + 25*theta -> kelengkungan menurun sepanjang busur
    th = np.linspace(0.5, 3.0, 160)
    r = 50.0 + 35.0 * th
    pts = [(200.0 + float(ri * math.cos(ti)), 200.0 - float(ri * math.sin(ti))) for ri, ti in zip(r, th)]
    res = run_phase3_analysis(pts, config=Phase3Config(smoothing_mode=SmoothingMode.LIGHT))
    assert res.curvature.curvature_cv is not None and res.curvature.curvature_cv > 0.20
    # Kelengkungan awal spiral (radius kecil) harus jauh lebih besar dari kelengkungan akhir (radius besar)
    samps = res.curvature.samples
    assert samps[len(samps) // 5].abs_kappa > 1.5 * samps[4 * len(samps) // 5].abs_kappa


def test_p3_ij_nearly_straight_and_short_arc_instability() -> None:
    """Test I & J: Kurva lurus & busur sangat pendek (10°) -> UNRELIABLE + INDETERMINATE tanpa crash."""
    # Garis lurus sempurna
    line_pts = [(float(x), 100.0) for x in np.linspace(20.0, 220.0, 100)]
    res_line = run_phase3_analysis(line_pts, config=Phase3Config(smoothing_mode=SmoothingMode.NONE))
    assert res_line.circle_fit.is_nearly_straight is True
    assert res_line.circle_fit.fit_quality == FitQualityStatus.UNRELIABLE
    assert res_line.arc_geometry.half_circle_class == HalfCircleClass.INDETERMINATE
    assert all(s.local_radius is None for s in res_line.curvature.samples)

    # Busur sangat pendek 10°
    short_pts = _sample_circle_arc_img((200.0, 200.0), 150.0, start_deg=-5.0, span_deg=10.0, n=60)
    res_short = run_phase3_analysis(short_pts, config=Phase3Config(smoothing_mode=SmoothingMode.NONE))
    assert res_short.circle_fit.fit_quality == FitQualityStatus.UNRELIABLE
    assert res_short.arc_geometry.half_circle_class == HalfCircleClass.INDETERMINATE
    assert any("pendek" in w.lower() for w in res_short.warnings)


def test_p3_kl_sensitivity_propagation_and_exports(tmp_path: Path) -> None:
    """Test K & L: Propagasi sensitivitas mask ke 180° + seluruh ekspor CSV/JSON/PNG/SVG."""
    pts = _sample_circle_arc_img((150.0, 150.0), 80.0, start_deg=-90.0, span_deg=180.0, n=180)
    # Buat dua mask varian: satu 172° dan satu 188° agar melintasi 180° -> straddles_180_deg = True
    def _mask_arc(span: float) -> np.ndarray:
        yy, xx = np.mgrid[0:300, 0:300]
        dx = xx - 150.0
        dy = -(yy - 150.0)
        rr = np.hypot(dx, dy)
        ang = np.degrees(np.arctan2(dy, dx))
        return (ang >= -span / 2.0) & (ang <= span / 2.0) & (np.abs(rr - 80.0) <= 4.0)

    res = run_phase3_analysis(
        pts,
        config=Phase3Config(smoothing_mode=SmoothingMode.NONE, half_circle_tolerance_deg=3.0),
        sensitivity_masks={"threshold_minus": _mask_arc(170.0), "threshold_plus": _mask_arc(192.0)},
    )
    assert res.sensitivity_range is not None
    assert res.sensitivity_range.straddles_180_deg is True
    # Karena span sensitivitas 22° > 2*tol(6°) melintasi 180°, klasifikasi aman -> INDETERMINATE!
    assert res.arc_geometry.half_circle_class == HalfCircleClass.INDETERMINATE

    base_img = np.zeros((300, 300), dtype=np.uint8)
    p1 = export_geometry_csv(res, tmp_path / "p3.csv")
    p2 = export_geometry_json(res, tmp_path / "p3.json")
    p3 = export_curvature_profile_csv(res, tmp_path / "p3_curv.csv")
    p4 = export_residuals_and_angles_csv(res, tmp_path / "p3_res.csv")
    p5 = export_geometry_overlay_png(res, base_img, tmp_path / "p3_ov.png")
    p6 = export_geometry_svg(res, tmp_path / "p3.svg", width=300, height=300)
    assert all(p.is_file() and p.stat().st_size > 50 for p in (p1, p2, p3, p4, p5, p6))
    assert "<svg" in p6.read_text(encoding="utf-8")
