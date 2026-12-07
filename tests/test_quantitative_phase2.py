"""Unit tests komprehensif untuk Phase 2 — Crescent Morphometry Engine (F16 Tests A–H)."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from hilalone.quantitative.data_source import (
    AnalysisChannel,
    SourceLayerKind,
    build_source_snapshot,
)
from hilalone.quantitative.phase2 import (
    CalibrationUnit,
    Phase2Config,
    PixelScaleCalibration,
    SegmentationMethod,
    export_mask_png,
    export_morphometry_csv,
    export_morphometry_json,
    export_morphometry_overlay_png,
    export_thickness_profile_csv,
    run_phase2_analysis,
)


def _make_annular_crescent(
    shape: tuple[int, int] = (300, 300),
    center: tuple[float, float] = (150.0, 150.0),
    radius: float = 80.0,
    half_width_fn: object = None,
    angle_min_deg: float = -75.0,
    angle_max_deg: float = 75.0,
) -> np.ndarray:
    """Membuat mask sabit sintetis presisi dengan jari-jari dan fungsi ketebalan diketahui."""
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w]
    dx = xx - center[0]
    dy = -(yy - center[1])  # Kartesian
    rr = np.hypot(dx, dy)
    ang = np.degrees(np.arctan2(dy, dx))
    in_ang = (ang >= angle_min_deg) & (ang <= angle_max_deg)
    if callable(half_width_fn):
        hw = half_width_fn(ang)
    else:
        hw = float(half_width_fn)
    return in_ang & (np.abs(rr - radius) <= hw)


def test_p2_a_straight_band_exact_area_length_and_width() -> None:
    """Test A: Pita lurus sintetis (panjang 100 px, tebal tepat 10 px) -> verifikasi luas, panjang, ketebalan."""
    mask = np.zeros((120, 160), dtype=bool)
    mask[50:60, 30:130] = True  # tepat 100 x 10 = 1000 px
    img = mask.astype(np.float32) * 200.0
    snap = build_source_snapshot(img, source_layer=SourceLayerKind.LINEAR_SCIENTIFIC, source_format="FITS")

    cfg = Phase2Config(
        channel=AnalysisChannel.MONO,
        segmentation_method=SegmentationMethod.MANUAL,
        cross_section_step_px=2.0,
        endpoint_guard_percent=10.0,
        run_sensitivity=True,
    )
    res = run_phase2_analysis(snap, config=cfg, manual_mask=mask)
    assert res.dimensions is not None
    assert res.dimensions.mask_area_px == 1000
    assert res.dimensions.bbox_width_px == 100
    assert res.dimensions.bbox_height_px == 10
    assert res.dimensions.min_feret_px == pytest.approx(10.0, abs=0.2)
    assert res.thickness is not None
    # Ketebalan interior cross-section harus tepat 10.0 px
    assert res.thickness.cross_section_interior_px.mean_val == pytest.approx(10.0, abs=0.25)
    assert res.thickness.cross_section_interior_px.median_val == pytest.approx(10.0, abs=0.25)
    assert len(res.sensitivity) >= 2  # erode_1px & dilate_1px


def test_p2_b_constant_width_crescent_arc() -> None:
    """Test B: Sabit sintetis berketebalan konstan (R=80, tebal 10 px, 150°)."""
    mask = _make_annular_crescent(radius=80.0, half_width_fn=5.0, angle_min_deg=-75.0, angle_max_deg=75.0)
    img = mask.astype(np.float32) * 150.0 + 20.0
    snap = build_source_snapshot(img, source_layer=SourceLayerKind.LINEAR_SCIENTIFIC, source_format="FITS")

    res = run_phase2_analysis(
        snap,
        config=Phase2Config(
            channel=AnalysisChannel.MONO,
            segmentation_method=SegmentationMethod.MANUAL,
            cross_section_step_px=2.0,
            endpoint_guard_percent=10.0,
            run_sensitivity=False,
        ),
        manual_mask=mask,
    )
    assert res.centerline is not None and res.thickness is not None
    # Panjang busur teoretis R * 150° = 80 * 2.61799 = 209.4 px (skeleton sedikit lebih pendek di kedua ujung oleh ~10 px)
    assert res.centerline.path_length_px is not None
    assert 180.0 <= res.centerline.path_length_px <= 230.0
    # Ketebalan interior ≈ 10 px
    assert res.thickness.cross_section_interior_px.median_val == pytest.approx(10.0, abs=0.8)


def test_p2_c_variable_width_crescent_tapered_tips() -> None:
    """Test C: Sabit berketebalan bervariasi (tebal 14 px di tengah, meruncing ke ujung)."""
    def _hw(ang_deg: np.ndarray) -> np.ndarray:
        return np.maximum(1.5, 7.0 * np.cos(np.radians(ang_deg)))

    mask = _make_annular_crescent(radius=85.0, half_width_fn=_hw, angle_min_deg=-75.0, angle_max_deg=75.0)
    img = mask.astype(np.float32) * 200.0
    snap = build_source_snapshot(img, source_layer=SourceLayerKind.LINEAR_SCIENTIFIC, source_format="FITS")
    res = run_phase2_analysis(
        snap,
        config=Phase2Config(
            channel=AnalysisChannel.MONO,
            segmentation_method=SegmentationMethod.MANUAL,
            cross_section_step_px=2.0,
            run_sensitivity=False,
        ),
        manual_mask=mask,
    )
    assert res.thickness is not None
    assert res.thickness.cross_section_full_px.max_val == pytest.approx(14.0, abs=1.2)
    assert (res.thickness.cross_section_full_px.min_val or 99.0) < (res.thickness.cross_section_full_px.max_val or 0.0) * 0.5


def test_p2_d_rotation_and_reflection_invariance() -> None:
    """Test D: Invariansi rotasi 0/90/180/270° dan flip H/V pada area, panjang centerline, dan ketebalan."""
    base_mask = _make_annular_crescent(shape=(240, 240), center=(120.0, 120.0), radius=70.0, half_width_fn=4.5)
    transforms = {
        "orig": base_mask,
        "rot90": np.rot90(base_mask, 1),
        "rot180": np.rot90(base_mask, 2),
        "rot270": np.rot90(base_mask, 3),
        "flip_h": np.fliplr(base_mask),
        "flip_v": np.flipud(base_mask),
    }
    areas, lengths, med_widths = [], [], []
    for m in transforms.values():
        snap = build_source_snapshot(m.astype(np.float32) * 100.0, source_format="FITS")
        r = run_phase2_analysis(
            snap,
            config=Phase2Config(
                channel=AnalysisChannel.MONO,
                segmentation_method=SegmentationMethod.MANUAL,
                cross_section_step_px=2.0,
                run_sensitivity=False,
            ),
            manual_mask=m,
        )
        assert r.dimensions and r.centerline and r.thickness
        areas.append(r.dimensions.mask_area_px)
        lengths.append(r.centerline.path_length_px or 0.0)
        med_widths.append(r.thickness.cross_section_interior_px.median_val or 0.0)

    assert len(set(areas)) == 1  # area piksel 100% identik
    assert (max(lengths) - min(lengths)) / max(lengths) < 0.025  # < 2.5% diskretisasi skeleton
    assert max(med_widths) - min(med_widths) < 0.6


def test_p2_ef_holes_and_multiple_components_never_auto_merged() -> None:
    """Test E & F: Lubang internal dan multiple komponen terpisah terdeteksi & TIDAK digabung otomatis."""
    mask = np.zeros((140, 200), dtype=bool)
    mask[40:56, 20:110] = True
    mask[46:50, 60:64] = False  # lubang internal (hole)
    mask[80:92, 130:170] = True  # komponen kedua terpisah

    snap = build_source_snapshot(mask.astype(np.float32) * 100.0, source_format="FITS")
    res = run_phase2_analysis(
        snap,
        config=Phase2Config(channel=AnalysisChannel.MONO, segmentation_method=SegmentationMethod.MANUAL, run_sensitivity=False),
        manual_mask=mask,
    )
    assert res.quality is not None
    assert res.quality.connected_components == 2
    assert res.quality.hole_count >= 1
    assert res.quality.primary_component_pixels < res.quality.total_mask_pixels
    assert any("TIDAK menggabungkan" in w for w in res.warnings)
    assert any("lubang" in w.lower() for w in res.warnings)


def test_p2_gh_thin_crescent_anisotropic_calibration_and_exports(tmp_path: Path) -> None:
    """Test G & H: Sabit sangat tipis (3 px) + kalibrasi skala anisotropik + ekspor PNG/CSV/JSON."""
    mask = np.zeros((100, 140), dtype=bool)
    mask[45:48, 20:120] = True  # tepat 3 px tebal, 100 px panjang
    img = mask.astype(np.float32) * 180.0
    snap = build_source_snapshot(img, source_format="FITS")

    cal = PixelScaleCalibration(
        enabled=True,
        unit=CalibrationUnit.ARCSEC,
        scale_x=2.0,
        scale_y=3.0,
        source_note="Anisotropic synthetic test",
    )
    res = run_phase2_analysis(
        snap,
        config=Phase2Config(
            channel=AnalysisChannel.MONO,
            segmentation_method=SegmentationMethod.MANUAL,
            cross_section_step_px=2.0,
            calibration=cal,
            run_sensitivity=False,
        ),
        manual_mask=mask,
    )
    assert res.dimensions and res.thickness
    assert any("sangat tipis" in w.lower() for w in res.warnings)
    assert res.dimensions.mask_area_px == 300
    assert res.dimensions.mask_area_cal == pytest.approx(300.0 * 2.0 * 3.0, rel=1e-6)
    assert res.thickness.cross_section_interior_px.median_val == pytest.approx(3.0, abs=0.25)
    # Normal pita horizontal mengarah ke Y -> skala ketebalan terkalibrasi = 3 px * scale_y(3.0) = 9.0 arcsec!
    assert res.thickness.cross_section_interior_cal.median_val == pytest.approx(9.0, abs=0.5)

    p1 = export_morphometry_csv(res, tmp_path / "p2.csv")
    p2 = export_morphometry_json(res, tmp_path / "p2.json")
    p3 = export_thickness_profile_csv(res, tmp_path / "p2_thick.csv")
    p4 = export_mask_png(res, tmp_path / "p2_mask.png")
    p5 = export_morphometry_overlay_png(res, img, tmp_path / "p2_overlay.png")
    assert all(p.is_file() and p.stat().st_size > 50 for p in (p1, p2, p3, p4, p5))
