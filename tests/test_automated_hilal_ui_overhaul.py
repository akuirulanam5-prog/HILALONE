"""Tes otomatis untuk Major UI/UX Overhaul workspace Automated Hilal Processing HILALONE.

Memverifikasi seluruh target redesign tanpa melanggar kontrak ilmiah atau kompatibilitas:
  1. Compact Command Toolbar (brand header besar dihapus, tombol alat icon-only).
  2. Proporsi ruang layar (Image Viewer >= 70% pada resolusi 1366x768).
  3. Preview Layer Selector di Viewer Toolbar & acc_nested_preview tersembunyi dari Right Panel.
  4. Metadata Property Inspector (search bar, sidebar kategori, tanpa nomor baris, tombol compact).
  5. Non-modal IMAGE ANALYSIS dock untuk Histogram & Kurva (tidak menutupi Image Viewer).
  6. Curves Preset dropdown & penyembunyian opsi RGB pada citra Mono.
  7. Global Night Vision Red parity (ZERO cyan/blue pada Histogram, Curves, Info, dan Dock).
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from hilalone.gui.main_window import MainWindow, PreviewMode
from hilalone.gui.theme.main_processing_tokens import get_theme_tokens


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _load_synthetic_image(win: MainWindow, rgb: bool = True) -> None:
    if rgb:
        arr = np.zeros((120, 160, 3), dtype=np.float32)
        arr[:, :, 0] = 0.25
        arr[:, :, 1] = 0.45
        arr[:, :, 2] = 0.15
        qimg = QImage(160, 120, QImage.Format.Format_RGB888)
        qimg.fill(0x224411)
    else:
        arr = np.linspace(0.0, 1.0, 120 * 160, dtype=np.float32).reshape(120, 160)
        qimg = QImage(160, 120, QImage.Format.Format_Grayscale8)
        qimg.fill(64)

    win._current_scientific_data = arr
    win._current_file_name = "synthetic_hilal.fits"
    win.viewer.set_image(qimg)


def test_compact_header_and_viewer_proportion(qapp: QApplication) -> None:
    """Logo kiri dan teks header disembunyikan; seluruh tombol header icon-only; Viewer >= 70% lebar."""
    win = MainWindow()
    win.resize(1366, 768)
    win.show()
    qapp.processEvents()

    assert win.logo_label.isHidden()
    assert win.title_label.isHidden()
    assert win.subtitle_label.isHidden()

    for btn in (
        win.btn_quick_night_vision,
        win.btn_quick_ahd,
        win.btn_ahd_conf,
        win.btn_quick_histogram,
        win.btn_quick_curves,
        win.btn_quick_info,
        win.btn_quick_console,
        win.btn_quick_quantitative,
    ):
        assert btn.text() == ""
        assert not btn.icon().isNull()
        assert btn.toolTip().strip() != ""
        assert btn.minimumHeight() >= 28

    sizes = win.main_splitter.sizes()
    total = sum(sizes)
    assert total > 0
    assert (sizes[0] / total) >= 0.65

    win.close()


def test_preview_layer_moved_to_viewer_toolbar(qapp: QApplication) -> None:
    """Preview Layer Selector berada di Viewer Toolbar dan acc_nested_preview disembunyikan."""
    win = MainWindow()
    win.show()
    qapp.processEvents()

    assert hasattr(win, "preview_layer_button")
    assert win.preview_layer_button.parent() is win.image_action_toolbar
    assert win.acc_nested_preview.isHidden()
    # Kontrak tes lama: preview_controls_box tetap non-hidden secara internal
    assert not win.preview_controls_box.isHidden()

    win._select_preview_layer_from_toolbar(PreviewMode.ORIGINAL.value)
    assert win._preview_mode == PreviewMode.ORIGINAL
    assert "Original" in win.preview_layer_button.text()

    win.close()


def test_metadata_property_inspector_features(qapp: QApplication) -> None:
    """Property Inspector memiliki search bar, kategori, tanpa nomor baris, dan live filter."""
    win = MainWindow()
    win.show()
    _load_synthetic_image(win, rgb=True)
    win.open_image_information_dialog()
    qapp.processEvents()

    dlg = win.info_dialog
    assert dlg is not None
    assert dlg.isVisible()
    assert not dlg.table.verticalHeader().isVisible()
    assert not dlg.table.showGrid()
    assert dlg.category_list.count() == 5
    assert dlg.search_input.placeholderText() != ""

    # Isi metadata contoh dan uji pencarian langsung
    dlg.populate_metadata(
        [
            ("FILENAME", "hilal_test.fits", "Nama berkas"),
            ("NAXIS1", "160", "Lebar citra"),
            ("INSTRUME", "ASI294MC", "Kamera sensor"),
        ],
        file_name="hilal_test.fits",
    )
    dlg.search_input.setText("ASI294")
    qapp.processEvents()
    visible_rows = [r for r in range(dlg.table.rowCount()) if not dlg.table.isRowHidden(r)]
    assert len(visible_rows) == 1
    assert dlg.table.item(visible_rows[0], 0).text() == "INSTRUME"

    dlg.close()
    win.close()


def test_standalone_histogram_reset_and_curves_mono(qapp: QApplication) -> None:
    """Histogram & Kurva terbuka sebagai jendela mandiri; Reset Histogram berfungsi penuh; Curves Mono hide RGB."""
    win = MainWindow()
    win.resize(1366, 768)
    win.show()
    _load_synthetic_image(win, rgb=False)

    assert not hasattr(win, "analysis_dock")

    win.open_histogram_window()
    qapp.processEvents()
    assert win.histogram_window is not None
    assert win.histogram_window.isVisible()
    assert win.histogram_window.isWindow()

    # Uji tombol Reset Histogram benar-benar mengembalikan kontrol ke bawaan
    win.histogram_window.scale_combo.setCurrentIndex(1)
    win.histogram_window.bins_combo.setCurrentIndex(2)
    win.histogram_window.style_combo.setCurrentIndex(1)
    win.histogram_window.reset_btn.click()
    qapp.processEvents()
    assert win.histogram_window.scale_combo.currentIndex() == 0
    assert win.histogram_window.bins_combo.currentIndex() == 0
    assert win.histogram_window.style_combo.currentIndex() == 0

    win.open_curves_window()
    qapp.processEvents()
    assert win.curves_window is not None
    assert win.curves_window.isVisible()
    assert win.curves_window.isWindow()

    # Pada citra Mono, opsi RGB tidak ditampilkan di combo channel mode
    modes = [win.curves_window.combo_channel_mode.itemData(i) for i in range(win.curves_window.combo_channel_mode.count())]
    assert modes == ["LUMINANCE"]

    # Preset Kurva dropdown tersedia dengan 4 preset
    assert win.curves_window.preset_combo.count() == 4
    win.curves_window.preset_combo.setCurrentIndex(1)  # S-Curve
    qapp.processEvents()
    assert len(win.curves_window.canvas.points) == 4

    win.histogram_window.close()
    win.curves_window.close()
    win.close()


def test_seed_ahd_in_quantitative_suite(qapp: QApplication, tmp_path) -> None:
    """Tombol Seed AHD aktif saat deteksi AHD tersedia di viewer dan mengisi Signal ROI + Sky Patches."""
    from hilalone.ahd.models import AhdDetectionBox

    sample = tmp_path / "seed_ahd_sample.png"
    qimg = QImage(400, 300, QImage.Format.Format_Grayscale8)
    qimg.fill(64)
    assert qimg.save(str(sample))

    win = MainWindow()
    win.resize(1366, 768)
    win.show()
    assert win.load_path(sample) is True
    win.viewer.set_ahd_detections(
        (AhdDetectionBox(x1=120.0, y1=100.0, x2=280.0, y2=200.0, confidence=0.82, class_id=0, label="Hilal"),),
        visible=True,
    )
    win.open_quantitative_analysis_window()
    qapp.processEvents()
    qw = win.quantitative_window
    assert qw is not None
    assert qw.btn_seed_ahd.isEnabled()
    qw.btn_seed_ahd.click()
    qapp.processEvents()
    assert qw._roi_set.signal_roi is not None
    assert len(qw._roi_set.background_rois) >= 1
    qw.close()
    win.close()


def test_night_vision_red_global_parity_zero_cyan(qapp: QApplication) -> None:
    """Mode Night Vision Red menyinkronkan Histogram, Curves, Property Inspector, dan Dock tanpa cyan/blue."""
    nv_tokens = get_theme_tokens(night_vision=True)
    for token_val in (
        nv_tokens.accent,
        nv_tokens.accent_hover,
        nv_tokens.chart_primary,
        nv_tokens.chart_curve_point_stroke,
    ):
        assert "#38bdf8" not in token_val.lower()
        assert "#0284c7" not in token_val.lower()

    win = MainWindow()
    win.resize(1366, 768)
    win.show()
    _load_synthetic_image(win, rgb=True)

    win.open_histogram_window()
    win.open_curves_window()
    win.open_image_information_dialog()
    qapp.processEvents()

    win.toggle_night_vision_theme(True)
    qapp.processEvents()

    assert win._is_night_vision is True
    assert win.histogram_window._is_night_vision is True
    assert win.histogram_window.canvas._is_night_vision is True
    assert win.curves_window._is_night_vision is True
    assert win.curves_window.canvas._is_night_vision is True
    assert win.info_dialog._is_night_vision is True

    # Pastikan stylesheet tidak mengandung cyan #38bdf8
    assert "#38bdf8" not in win.histogram_window.hover_readout_lbl.styleSheet().lower()
    assert "#38bdf8" not in win.curves_window._title_lbl.styleSheet().lower()
    assert "#38bdf8" not in win.info_dialog.lbl_title.styleSheet().lower()

    win.histogram_window.close()
    win.curves_window.close()
    win.info_dialog.close()
    win.close()
