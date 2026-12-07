"""Unit tests komprehensif untuk Phase 1 — Photometric Analysis Engine (E17 Tests 1–7)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from hilalone.quantitative.data_source import (
    AnalysisChannel,
    DataQualityClass,
    DetectorCalibrationParams,
    SourceDomain,
    SourceLayerKind,
    build_source_snapshot,
)
from hilalone.quantitative.phase1 import (
    BackgroundEstimator,
    MeasurementStatus,
    MultiBackgroundMode,
    NoiseEstimator,
    PhotometricConfig,
    export_histogram_csv,
    export_photometry_csv,
    export_photometry_json,
    export_roi_json,
    run_photometric_analysis,
)
from hilalone.quantitative.roi import RoiKind, RoiRegion, RoiShapeType


def _rect_roi(rid: str, kind: RoiKind, x: float, y: float, w: float, h: float) -> RoiRegion:
    return RoiRegion(region_id=rid, kind=kind, shape_type=RoiShapeType.RECTANGLE, rect=(x, y, w, h))


def test_p1_01_constant_background_zero_noise_safe_not_available() -> None:
    """Test 1: Background konstan (sigma_b = 0) -> Local SNR harus NOT AVAILABLE, bukan 0 atau crash."""
    img = np.full((120, 120), 100.0, dtype=np.float32)
    img[40:60, 40:60] = 150.0
    snap = build_source_snapshot(img, source_layer=SourceLayerKind.LINEAR_SCIENTIFIC, source_format="FITS")
    sig = _rect_roi("S1", RoiKind.SIGNAL, 40, 40, 20, 20)
    bg = _rect_roi("B1", RoiKind.BACKGROUND, 10, 10, 20, 20)

    res = run_photometric_analysis(snap, sig, [bg], PhotometricConfig(channel=AnalysisChannel.MONO))
    assert res.background_noise_used == pytest.approx(0.0, abs=1e-12)
    assert res.local_snr.status == MeasurementStatus.NOT_AVAILABLE
    assert res.local_snr.value is None
    assert res.cnr.status == MeasurementStatus.NOT_AVAILABLE
    assert res.relative_contrast.value == pytest.approx((150.0 - 100.0) / (150.0 + 100.0), rel=1e-6)
    assert res.weber_contrast.value == pytest.approx((150.0 - 100.0) / 100.0, rel=1e-6)
    assert res.integrated_snr.status == MeasurementStatus.NOT_AVAILABLE  # tidak ada variance map / gain+rdnoise


def test_p1_02_gaussian_noise_mad_and_local_snr_accuracy() -> None:
    """Test 2: Noise Gaussian diketahui (mu_b=100, sigma=5, mu_s=125) -> akurasi MAD, Local SNR, CNR, Kontras."""
    rng = np.random.default_rng(42)
    img = rng.normal(loc=100.0, scale=5.0, size=(300, 300)).astype(np.float32)
    img[100:150, 100:150] = rng.normal(loc=125.0, scale=5.0, size=(50, 50)).astype(np.float32)

    snap = build_source_snapshot(img, source_layer=SourceLayerKind.LINEAR_SCIENTIFIC, source_format="FITS")
    sig = _rect_roi("S1", RoiKind.SIGNAL, 100, 100, 50, 50)
    bg = _rect_roi("B1", RoiKind.BACKGROUND, 10, 10, 80, 80)

    res = run_photometric_analysis(
        snap,
        sig,
        [bg],
        PhotometricConfig(
            channel=AnalysisChannel.MONO,
            background_estimator=BackgroundEstimator.MEDIAN,
            noise_estimator=NoiseEstimator.MAD,
            sigma_clip_enabled=False,
        ),
    )
    assert res.combined_background is not None
    assert res.combined_background.median == pytest.approx(100.0, abs=0.4)
    assert res.combined_background.robust_sigma_mad == pytest.approx(5.0, abs=0.4)
    # Teoretis Local SNR = (125 - 100) / 5 = 5.0
    assert res.local_snr.status == MeasurementStatus.AVAILABLE
    assert res.local_snr.value == pytest.approx(5.0, abs=0.45)
    # Teoretis CNR = 25 / sqrt(5^2 + 5^2) = 3.5355
    assert res.cnr.status == MeasurementStatus.AVAILABLE
    assert res.cnr.value == pytest.approx(25.0 / math.sqrt(50.0), abs=0.35)
    # Tanda negatif juga dipertahankan saat sinyal lebih gelap dari background
    img_dark = img.copy()
    img_dark[100:150, 100:150] = rng.normal(loc=75.0, scale=5.0, size=(50, 50)).astype(np.float32)
    snap_d = build_source_snapshot(img_dark, source_layer=SourceLayerKind.LINEAR_SCIENTIFIC, source_format="FITS")
    res_d = run_photometric_analysis(snap_d, sig, [bg], PhotometricConfig(channel=AnalysisChannel.MONO, sigma_clip_enabled=False))
    assert res_d.local_snr.value is not None and res_d.local_snr.value < -4.0


def test_p1_03_outlier_robustness_and_sigma_clipping() -> None:
    """Test 3: Outlier bintang/hot pixel pada background -> MAD & sigma clipping menolak outlier akurat."""
    rng = np.random.default_rng(7)
    img = rng.normal(loc=200.0, scale=4.0, size=(200, 200)).astype(np.float32)
    # Sisipkan 25 hot pixel ekstrem di dalam background ROI (10..90, 10..90)
    img[20:25, 20:25] = 5000.0
    img[120:150, 120:150] = 240.0

    snap = build_source_snapshot(img, source_layer=SourceLayerKind.LINEAR_SCIENTIFIC, source_format="FITS")
    sig = _rect_roi("S1", RoiKind.SIGNAL, 120, 120, 30, 30)
    bg = _rect_roi("B1", RoiKind.BACKGROUND, 10, 10, 80, 80)

    res_clip = run_photometric_analysis(
        snap,
        sig,
        [bg],
        PhotometricConfig(channel=AnalysisChannel.MONO, sigma_clip_enabled=True, sigma_clip_sigma=3.0),
    )
    assert res_clip.combined_background is not None
    assert res_clip.combined_background.clipped_pixels >= 25
    assert res_clip.combined_background.median == pytest.approx(200.0, abs=0.5)
    assert res_clip.combined_background.robust_sigma_mad == pytest.approx(4.0, abs=0.5)


def test_p1_04_multi_background_spatial_variation_and_inconsistency_warning() -> None:
    """Test 4: Multi-Background dengan gradien kuat -> melaporkan variasi spasial & peringatan inkonsistensi."""
    rng = np.random.default_rng(123)
    img = rng.normal(loc=100.0, scale=3.0, size=(200, 200)).astype(np.float32)
    # Gradien spasial signifikan di sisi kanan
    img[:, 120:] += 40.0
    img[80:110, 80:110] = 160.0

    snap = build_source_snapshot(img, source_layer=SourceLayerKind.LINEAR_SCIENTIFIC, source_format="FITS")
    sig = _rect_roi("S1", RoiKind.SIGNAL, 80, 80, 30, 30)
    b1 = _rect_roi("B1", RoiKind.BACKGROUND, 15, 15, 40, 40)
    b2 = _rect_roi("B2", RoiKind.BACKGROUND, 135, 15, 40, 40)

    res = run_photometric_analysis(
        snap,
        sig,
        [b1, b2],
        PhotometricConfig(channel=AnalysisChannel.MONO, multi_bg_mode=MultiBackgroundMode.MEDIAN_OF_MEDIANS),
    )
    assert len(res.background_regions) == 2
    assert res.bg_spatial_median_range is not None and res.bg_spatial_median_range > 30.0
    assert res.bg_spatial_consistent is False
    assert any("Ketidakkonsistenan spasial" in w for w in res.warnings)


@pytest.mark.parametrize(
    "dtype,fmt,expected_class,expected_domain",
    [
        (np.uint8, "PNG", DataQualityClass.CLASS_D, SourceDomain.DISPLAY_DOMAIN),
        (np.uint16, "TIFF", DataQualityClass.CLASS_B, SourceDomain.SCIENTIFIC_LINEAR),
        (np.float32, "FITS", DataQualityClass.CLASS_B, SourceDomain.SCIENTIFIC_LINEAR),
    ],
)
def test_p1_05_dtypes_mono_and_rgb_channels_and_classification(
    dtype: type,
    fmt: str,
    expected_class: DataQualityClass,
    expected_domain: SourceDomain,
) -> None:
    """Test 5: Konsistensi uint8, uint16, float32 pada mono & RGB serta klasifikasi Class A/B/C/D."""
    rng = np.random.default_rng(11)
    rgb = np.zeros((100, 100, 3), dtype=dtype)
    base = 40 if dtype == np.uint8 else (2000 if dtype == np.uint16 else 100.0)
    noise = rng.normal(0.0, 2.0, size=(100, 100))
    rgb[:, :, 0] = np.clip(base + noise, 0, 255 if dtype == np.uint8 else 65535).astype(dtype)
    rgb[:, :, 1] = np.clip(base + 10 + noise, 0, 255 if dtype == np.uint8 else 65535).astype(dtype)
    rgb[:, :, 2] = np.clip(base + 20 + noise, 0, 255 if dtype == np.uint8 else 65535).astype(dtype)
    rgb[40:60, 40:60, 0] = (base + 30)

    snap = build_source_snapshot(rgb, source_layer=SourceLayerKind.ORIGINAL_SCIENTIFIC, source_format=fmt)
    assert snap.data_class == expected_class
    assert snap.source_domain == expected_domain

    sig = _rect_roi("S1", RoiKind.SIGNAL, 40, 40, 20, 20)
    bg = _rect_roi("B1", RoiKind.BACKGROUND, 10, 10, 25, 25)
    res_r = run_photometric_analysis(snap, sig, [bg], PhotometricConfig(channel=AnalysisChannel.RED))
    res_l = run_photometric_analysis(snap, sig, [bg], PhotometricConfig(channel=AnalysisChannel.LUMINANCE))
    assert res_r.local_snr.status == MeasurementStatus.AVAILABLE
    assert res_l.local_snr.status == MeasurementStatus.AVAILABLE
    # Kanal RED memiliki lonjakan +30 penuh, sedangkan LUMINANCE hanya 0.2126*30 -> SNR RED > SNR LUM
    assert (res_r.local_snr.value or 0) > (res_l.local_snr.value or 0)


def test_p1_06_nan_inf_overlap_oob_and_weber_zero_guard() -> None:
    """Test 6: NaN/Inf masking, deteksi overlap Signal-Background, OOB ROI, dan Weber bg<=0 guard."""
    rng = np.random.default_rng(99)
    img = rng.normal(loc=0.0, scale=2.0, size=(100, 100)).astype(np.float32)
    img[40:60, 40:60] += 30.0
    img[42, 42] = np.nan
    img[43, 43] = np.inf
    img[15, 15] = np.nan

    snap = build_source_snapshot(img, source_layer=SourceLayerKind.LINEAR_SCIENTIFIC, source_format="FITS")
    sig = _rect_roi("S1", RoiKind.SIGNAL, 40, 40, 20, 20)
    # Background sengaja overlap sebagian dengan Signal ROI dan menyentuh tepi negatif (OOB)
    bg_ov = _rect_roi("B1", RoiKind.BACKGROUND, -5, 10, 55, 40)

    res = run_photometric_analysis(snap, sig, [bg_ov], PhotometricConfig(channel=AnalysisChannel.MONO))
    assert res.signal_stats is not None and res.signal_stats.invalid_pixels == 2
    assert res.overlap_pixel_count > 0
    assert "B1" in res.overlapping_bg_ids
    assert any("overlap" in w.lower() for w in res.warnings)
    assert res.weber_contrast.status == MeasurementStatus.NOT_AVAILABLE  # mu_b ≈ 0


def test_p1_07_integrated_photometric_snr_variance_map_and_detector_model(tmp_path: Path) -> None:
    """Test 7: Integrated Photometric SNR aktif bila variance_map atau gain+read_noise eksplisit, + uji ekspor."""
    rng = np.random.default_rng(2026)
    img = rng.normal(loc=100.0, scale=4.0, size=(120, 120)).astype(np.float32)
    img[40:60, 40:60] = rng.normal(loc=120.0, scale=4.0, size=(20, 20)).astype(np.float32)
    vmap = np.full((120, 120), 16.0, dtype=np.float32)

    snap_v = build_source_snapshot(
        img,
        source_layer=SourceLayerKind.LINEAR_SCIENTIFIC,
        source_format="FITS",
        calibration=DetectorCalibrationParams(variance_map=vmap, data_unit="ADU"),
    )
    assert snap_v.data_class == DataQualityClass.CLASS_A
    sig = _rect_roi("S1", RoiKind.SIGNAL, 40, 40, 20, 20)
    bg = _rect_roi("B1", RoiKind.BACKGROUND, 10, 10, 25, 25)

    res_v = run_photometric_analysis(snap_v, sig, [bg], PhotometricConfig(channel=AnalysisChannel.MONO))
    assert res_v.integrated_snr.status == MeasurementStatus.AVAILABLE
    assert res_v.integrated_snr.value is not None and res_v.integrated_snr.value > 20.0

    # Juga uji mode gain + read noise
    snap_g = build_source_snapshot(
        img,
        source_layer=SourceLayerKind.LINEAR_SCIENTIFIC,
        source_format="FITS",
        calibration=DetectorCalibrationParams(gain_e_per_adu=2.0, read_noise_e=5.0),
    )
    res_g = run_photometric_analysis(snap_g, sig, [bg], PhotometricConfig(channel=AnalysisChannel.MONO))
    assert res_g.integrated_snr.status == MeasurementStatus.AVAILABLE
    assert res_g.integrated_snr.value is not None and res_g.integrated_snr.value > 10.0

    # Uji seluruh ekspor Phase 1
    p_csv = export_photometry_csv(res_v, tmp_path / "p1.csv")
    p_json = export_photometry_json(res_v, tmp_path / "p1.json")
    p_roi = export_roi_json(res_v, tmp_path / "p1_roi.json")
    p_hist = export_histogram_csv(res_v, tmp_path / "p1_hist.csv")
    assert all(p.is_file() and p.stat().st_size > 50 for p in (p_csv, p_json, p_roi, p_hist))
    payload = json.loads(p_json.read_text(encoding="utf-8"))
    assert payload["metrics"]["integrated_snr"]["status"] == "AVAILABLE"
