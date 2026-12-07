"""Automated UI/UX, Icon Registry, Tooltip, Accessibility, Stale-State & Responsiveness Tests."""

from __future__ import annotations

import numpy as np
import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication, QToolButton

from hilalone.gui.components.icon_registry import (
    TOOL_ICON_SPECS,
    render_svg_qicon,
    resolve_icons_dir,
)
from hilalone.gui.quantitative import CanvasTool, QuantitativeAnalysisWindow
from hilalone.quantitative.data_source import SourceLayerKind, build_source_snapshot
from hilalone.quantitative.roi import RoiKind, RoiRegion, RoiShapeType


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def _make_sample_img() -> np.ndarray:
    rng = np.random.default_rng(55)
    img = rng.normal(loc=40.0, scale=2.0, size=(240, 240)).astype(np.float32)
    yy, xx = np.mgrid[0:240, 0:240]
    rr = np.hypot(xx - 120.0, -(yy - 120.0))
    ang = np.degrees(np.arctan2(-(yy - 120.0), xx - 120.0))
    img[(ang >= -80.0) & (ang <= 80.0) & (np.abs(rr - 65.0) <= 4.5)] += 70.0
    return img


def test_icon_registry_all_36_svgs_exist_and_render_both_themes(qapp: QApplication) -> None:
    icons_dir = resolve_icons_dir()
    assert icons_dir.is_dir()
    assert len(TOOL_ICON_SPECS) >= 36
    for icon_id, spec in TOOL_ICON_SPECS.items():
        svg_path = icons_dir / spec.svg_filename
        assert svg_path.is_file(), f"Missing SVG: {svg_path}"
        for nv in (False, True):
            qicon = render_svg_qicon(icon_id, night_vision=nv, size=18)
            assert not qicon.isNull(), f"Null QIcon for {icon_id} (night_vision={nv})"


def test_every_icon_toolbutton_has_tooltip_and_accessibility(qapp: QApplication) -> None:
    win = QuantitativeAnalysisWindow()
    try:
        tool_buttons = [
            b for b in win.findChildren(QToolButton)
            if b.objectName() not in ("ScrollLeftButton", "ScrollRightButton")
        ]
        assert len(tool_buttons) >= 25
        for btn in tool_buttons:
            assert not btn.icon().isNull(), f"ToolButton missing icon: {btn.accessibleName()}"
            tt = btn.toolTip().strip()
            assert tt and "—" in tt, f"ToolButton missing standardized tooltip: {tt!r}"
            assert btn.statusTip().strip(), f"ToolButton missing statusTip: {btn.accessibleName()}"
            assert btn.accessibleName().strip(), f"ToolButton missing accessibleName: {tt}"
            assert btn.accessibleDescription().strip(), f"ToolButton missing accessibleDescription: {tt}"
    finally:
        win.close()


def test_phase_status_stale_tracking_mask_undo_and_escape(qapp: QApplication) -> None:
    img = _make_sample_img()
    snap = build_source_snapshot(img, source_layer=SourceLayerKind.LINEAR_SCIENTIFIC, filename="audit.fits", source_format="FITS")

    win = QuantitativeAnalysisWindow()
    try:
        win.set_source_snapshots({SourceLayerKind.LINEAR_SCIENTIFIC: snap}, ahd_bbox=(120.0, 50.0, 195.0, 190.0))
        assert win._phase_states == {"P1": "IDLE", "P2": "IDLE", "P3": "IDLE"}

        win.seed_roi_from_ahd()
        win.run_analysis("ALL", synchronous=True)
        assert win._phase_states == {"P1": "VALID", "P2": "VALID", "P3": "VALID"}

        # Mengubah ROI harus menandai P1/P2/P3 sebagai STALE
        win._on_roi_created(RoiRegion("B9", RoiKind.BACKGROUND, RoiShapeType.RECTANGLE, rect=(10.0, 10.0, 30.0, 30.0)))
        assert win._phase_states["P1"] == "STALE"
        assert win._phase_states["P2"] == "STALE"
        assert win._phase_states["P3"] == "STALE"

        # Uji Mask Brush + Undo/Redo terpadu
        win._on_mask_stroke(150.0, 120.0, 5.0, False)
        win._on_mask_stroke_finished()
        assert win._manual_mask is not None and int(np.count_nonzero(win._manual_mask)) > 0
        win._undo_last()
        assert win._manual_mask is None
        win._redo_last()
        assert win._manual_mask is not None and int(np.count_nonzero(win._manual_mask)) > 0

        # Uji Escape membatalkan poligon aktif dan kembali ke PAN
        win._select_tool(CanvasTool.SIGNAL_POLYGON)
        win.canvas._poly_points_img.append((20.0, 20.0))
        ev = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)
        win.canvas.keyPressEvent(ev)
        assert win.canvas._tool == CanvasTool.PAN
        assert len(win.canvas._poly_points_img) == 0

        # Uji Toggle Collapse Panel Kanan
        win.btn_toggle_panel.setChecked(False)
        assert win.tabs.isHidden()
        win.btn_toggle_panel.setChecked(True)
        assert not win.tabs.isHidden()
    finally:
        win.close()


@pytest.mark.parametrize("w,h", [(1280, 720), (1366, 768), (1600, 900), (1920, 1080)])
def test_desktop_responsiveness_and_no_mnemonic_bug(qapp: QApplication, w: int, h: int) -> None:
    win = QuantitativeAnalysisWindow()
    try:
        win.resize(w, h)
        win.show()
        qapp.processEvents()
        # Cek semua tab menggunakan && (literal &) bukan mnemonic liar
        for i in range(win.tabs.count()):
            txt = win.tabs.tabText(i)
            if "&" in txt:
                assert "&&" in txt, f"Unescaped '&' mnemonic in tab text: {txt!r}"
        assert win.canvas.width() >= 360
        assert win.tabs.width() >= 400
    finally:
        win.close()
