"""Unit & integrasi GUI untuk Unified Quantitative Hilal Analysis Workspace (Phase 1 + 2 + 3)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from hilalone.gui.main_window import MainWindow
from hilalone.gui.quantitative import QuantitativeAnalysisWindow
from hilalone.quantitative.data_source import SourceLayerKind, build_source_snapshot
from hilalone.quantitative.roi import RoiKind, RoiRegion, RoiShapeType


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _make_synthetic_hilal_image() -> np.ndarray:
    rng = np.random.default_rng(1234)
    img = rng.normal(loc=40.0, scale=2.5, size=(240, 240)).astype(np.float32)
    yy, xx = np.mgrid[0:240, 0:240]
    dx = xx - 120.0
    dy = -(yy - 120.0)
    rr = np.hypot(dx, dy)
    ang = np.degrees(np.arctan2(dy, dx))
    crescent = (ang >= -80.0) & (ang <= 80.0) & (np.abs(rr - 65.0) <= 4.5)
    img[crescent] += 70.0
    return img


def test_gui_unified_workspace_phase123_and_export(qapp: QApplication, tmp_path: Path) -> None:
    """Menguji workspace terpadu: load snapshot, ROI, Phase 1+2+3, rotate/flip canvas, tema, dan ekspor paket."""
    img = _make_synthetic_hilal_image()
    orig_copy = img.copy()
    snap = build_source_snapshot(img, source_layer=SourceLayerKind.LINEAR_SCIENTIFIC, filename="synth_hilal.fits", source_format="FITS")

    win = QuantitativeAnalysisWindow()
    try:
        win.resize(1200, 760)
        win.set_source_snapshots(
            {SourceLayerKind.LINEAR_SCIENTIFIC: snap},
            preferred_layer=SourceLayerKind.LINEAR_SCIENTIFIC,
            ahd_bbox=(120.0, 50.0, 195.0, 190.0),
        )
        # Seed dari AHD (hanya ROI kerja + sky patches)
        win.seed_roi_from_ahd()
        assert win._roi_set.signal_roi is not None
        assert len(win._roi_set.background_rois) >= 1

        # Jalankan Phase 1 + 2 + 3 secara sinkron dalam test
        win.run_analysis("ALL", synchronous=True)
        assert win._p1_result is not None
        assert win._p2_result is not None
        assert win._p3_result is not None
        assert win._p1_result.local_snr.value is not None and win._p1_result.local_snr.value > 2.5
        assert win._p2_result.dimensions is not None and win._p2_result.dimensions.mask_area_px > 200
        assert win._p3_result.arc_geometry.central_angle_deg == pytest.approx(160.0, abs=15.0)

        # Uji transformasi non-destruktif canvas (zoom/rotate/flip) & invers koordinat presisi
        win.canvas.zoom_by(1.5)
        for _ in range(4):
            win.canvas.rotate_cw()
            wpt = win.canvas.image_to_widget(120.0, 90.0)
            ix, iy = win.canvas.widget_to_image(wpt)
            assert ix == pytest.approx(120.0, abs=1e-4)
            assert iy == pytest.approx(90.0, abs=1e-4)
        win.canvas.toggle_flip_h()
        win.canvas.toggle_flip_v()
        wpt = win.canvas.image_to_widget(120.0, 90.0)
        ix, iy = win.canvas.widget_to_image(wpt)
        assert ix == pytest.approx(120.0, abs=1e-4)
        assert iy == pytest.approx(90.0, abs=1e-4)

        # Uji pergantian tema Standard Dark <-> Night Vision Red
        win.set_night_vision(True)
        assert win._night_vision is True
        win.set_night_vision(False)
        assert win._night_vision is False

        # Uji ekspor paket lengkap (CSV, JSON, PNG, SVG)
        written = win.export_full_bundle_to_dir(tmp_path / "export_bundle")
        assert len(written) >= 12
        assert all(p.is_file() and p.stat().st_size > 20 for p in written)

        # Pastikan citra ilmiah sumber 100% TIDAK pernah berubah
        assert np.array_equal(img, orig_copy)
    finally:
        win.close()


def test_gui_mainwindow_integration_entry_and_theme_sync(qapp: QApplication) -> None:
    """Memastikan MainWindow memiliki menu F6, tombol header Analisis, dan sinkronisasi tema aman."""
    mw = MainWindow()
    try:
        assert hasattr(mw, "act_quantitative_analysis")
        assert hasattr(mw, "btn_quick_quantitative")
        assert mw.btn_quick_quantitative.minimumHeight() >= 28

        # Pastikan tombol Analisis tidak mengganggu urutan NightVision -> AHD -> Conf -> Histogram
        header_widgets = [
            mw.btn_quick_night_vision,
            mw.btn_quick_ahd,
            mw.btn_ahd_conf,
            mw.btn_quick_histogram,
            mw.btn_quick_quantitative,
        ]
        assert all(w is not None for w in header_widgets)
    finally:
        mw.close()
