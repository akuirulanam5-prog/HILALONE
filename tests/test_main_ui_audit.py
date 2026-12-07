"""Automated Main Application UI/UX, Iconography, Accessibility, Theme & Layout Tests."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication

from hilalone.gui.icons import create_themed_vector_icon, create_vector_icon
from hilalone.gui.main_window import MainWindow


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_main_new_vector_icons_render_both_themes(qapp: QApplication) -> None:
    for name in ("quantitative", "panel-right", "scan-eye", "zoom-in", "zoom-out", "negative-view", "save", "camera"):
        assert not create_vector_icon(name, size=20).isNull()
        assert not create_themed_vector_icon(name, night_vision=False, size=20).isNull()
        assert not create_themed_vector_icon(name, night_vision=True, size=20).isNull()


def test_main_header_and_viewer_toolbar_accessibility_and_tooltips(qapp: QApplication) -> None:
    win = MainWindow()
    try:
        header_btns = [
            win.btn_quick_night_vision,
            win.btn_quick_ahd,
            win.btn_ahd_conf,
            win.btn_quick_histogram,
            win.btn_quick_curves,
            win.btn_quick_info,
            win.btn_quick_console,
            win.btn_quick_quantitative,
        ]
        for btn in header_btns:
            assert btn.accessibleName().strip(), f"Header button missing accessibleName: {btn.text()}"
            assert btn.accessibleDescription().strip(), f"Header button missing accessibleDescription: {btn.text()}"
            assert btn.toolTip().strip(), f"Header button missing toolTip: {btn.text()}"

        viewer_btns = [
            win.magnifier_button,
            win.zoom_out_button,
            win.zoom_in_button,
            win.fit_image_button,
            win.original_size_button,
            win.rotate_ccw_button,
            win.rotate_cw_button,
            win.flip_horizontal_button,
            win.flip_vertical_button,
            win.negative_view_button,
            win.save_result_action_button,
            win.snapshot_button,
            win.toggle_info_panel_button,
        ]
        for btn in viewer_btns:
            assert not btn.icon().isNull()
            assert "—" in btn.toolTip(), f"Non-standard viewer toolbar tooltip: {btn.toolTip()!r}"
            assert btn.statusTip().strip()
            assert btn.accessibleName().strip()
            assert btn.accessibleDescription().strip()
    finally:
        win.close()


def test_main_right_panel_collapse_label_and_status_bar(qapp: QApplication) -> None:
    win = MainWindow()
    try:
        # Tidak terpotong lagi
        assert "Pengaturan Lanjutan" in win.acc_nested_adv_settings.title_label.text()
        assert "Advanced Settings" not in win.acc_nested_adv_settings.title_label.text()

        # Status pixel info tersembunyi bila kosong (tidak meninggalkan separator | |)
        assert win.status_pixel_info.isHidden()

        # Toggle collapse & expand panel kanan sinkron dengan menu F8 & tombol toolbar
        win.toggle_info_panel(False)
        assert win.info_panel_widget.isHidden()
        assert not win.act_toggle_info_panel.isChecked()
        assert not win.toggle_info_panel_button.isChecked()

        win.toggle_info_panel(True)
        assert not win.info_panel_widget.isHidden()
        assert win.act_toggle_info_panel.isChecked()
        assert win.toggle_info_panel_button.isChecked()

        # Sinkronisasi tema Night Vision Red termasuk tombol Analisis & Panel Kanan
        win.toggle_night_vision_theme(True, persist=False)
        assert not win.btn_quick_quantitative.icon().isNull()
        assert not win.toggle_info_panel_button.icon().isNull()
        win.toggle_night_vision_theme(False, persist=False)
    finally:
        win.close()


@pytest.mark.parametrize("w,h", [(1280, 720), (1366, 768), (1600, 900), (1920, 1080)])
def test_main_window_desktop_responsiveness(qapp: QApplication, w: int, h: int) -> None:
    win = MainWindow()
    try:
        win.resize(w, h)
        win.show()
        qapp.processEvents()
        assert win.viewer.width() > win.info_panel_widget.width()
    finally:
        win.close()
