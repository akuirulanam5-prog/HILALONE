"""Workspace terpadu Quantitative Hilal Analysis (Phase 1 + Phase 2 + Phase 3) untuk HILALONE.

Dirancang mengikuti HILALONE Design System:
  * Icon-only SVG toolbar bergrup dengan tooltip standar & aksesibilitas Qt penuh.
  * Text/Icon+Text pada aksi primer & destruktif (dengan konfirmasi aman).
  * Strip status fase (Belum / Selesai / Stale) saat source, kanal, ROI, atau mask berubah.
  * Strip metrik hairline tanpa card soup; angka monospasi; kontras tinggi pada Dark & Night Vision Red.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import numpy as np
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from hilalone.core.logging import LogModule, get_logger
from hilalone.gui.components.icon_registry import apply_tool_button_spec, render_svg_qicon
from hilalone.gui.quantitative.quantitative_canvas import CanvasTool, QuantitativeCanvas
from hilalone.gui.quantitative.quantitative_charts import (
    CurvatureResidualChart,
    PhotometricHistogramChart,
    ThicknessProfileChart,
)
from hilalone.gui.quantitative.quantitative_worker import (
    QuantitativeAnalysisWorker,
    QuantitativeBundle,
)
from hilalone.quantitative.data_source import (
    AnalysisChannel,
    DataQualityClass,
    QuantitativeSourceSnapshot,
    SourceLayerKind,
)
from hilalone.quantitative.phase1 import (
    FORMULA_DOCS,
    BackgroundEstimator,
    MeasurementStatus,
    MultiBackgroundMode,
    NoiseEstimator,
    PhotometricConfig,
    PhotometricResult,
    export_histogram_csv,
    export_photometry_csv,
    export_photometry_json,
    export_roi_json,
)
from hilalone.quantitative.phase2 import (
    CalibrationUnit,
    Phase2Config,
    Phase2Result,
    PixelScaleCalibration,
    SegmentationMethod,
    SignalPolarity,
    edit_mask_brush,
    export_mask_png,
    export_morphometry_csv,
    export_morphometry_json,
    export_morphometry_overlay_png,
    export_thickness_profile_csv,
)
from hilalone.quantitative.phase3 import (
    HalfCircleClass,
    Phase3Config,
    Phase3Result,
    RobustLossType,
    SmoothingMode,
    export_curvature_profile_csv,
    export_geometry_csv,
    export_geometry_json,
    export_geometry_overlay_png,
    export_geometry_svg,
    export_residuals_and_angles_csv,
)
from hilalone.quantitative.roi import QuantitativeRoiSet, RoiKind, RoiRegion, RoiShapeType


def _fmt_num(val: float | None, digits: int = 4, suffix: str = "") -> str:
    if val is None:
        return "Not Available"
    return f"{val:.{digits}g}{suffix}"


def _build_stylesheet(night_vision: bool) -> str:
    """Stylesheet berbasis token HILALONE Design System tanpa card soup & tanpa border tebal dekoratif."""
    if night_vision:
        return """
        QMainWindow, QWidget { background-color: #120608; color: #F4CCCC; font-family: 'Segoe UI'; font-size: 9pt; }
        QGroupBox {
            border: 0px; border-top: 1px solid #4D1E23; margin-top: 10px; padding-top: 8px;
            font-weight: 600; color: #FFA8A8;
        }
        QGroupBox::title { subcontrol-origin: margin; left: 2px; padding: 0 4px 0 0; }
        QPushButton {
            background-color: #240C10; border: 1px solid #5E232A; border-radius: 4px;
            padding: 4px 9px; color: #F9D8D8;
        }
        QPushButton:hover { background-color: #361218; border-color: #8F323B; }
        QPushButton:pressed { background-color: #4A1820; }
        QPushButton:disabled { color: #6E3A40; border-color: #361419; }
        QPushButton:focus, QToolButton:focus { border: 2px solid #FF6B6B; }
        QPushButton#primaryRunBtn {
            background-color: #991B1B; border: 1px solid #EF4444; color: #FFFFFF;
            font-weight: 700; padding: 5px 12px;
        }
        QPushButton#primaryRunBtn:hover { background-color: #B91C1C; }
        QToolButton {
            background-color: #1D0A0D; border: 1px solid #4D1E23; border-radius: 4px;
            padding: 4px; color: #F4CCCC;
        }
        QToolButton:hover { background-color: #331117; border-color: #8F323B; }
        QToolButton:checked { background-color: #8F1D27; border: 1px solid #FF6B6B; color: #FFFFFF; }
        QToolButton:disabled { color: #6E3A40; border-color: #2E1115; }
        QComboBox, QSpinBox, QDoubleSpinBox, QListWidget, QTableWidget, QTextEdit {
            background-color: #1A080B; border: 1px solid #4D1E23; border-radius: 4px;
            color: #F6D1D1; padding: 2px 5px;
        }
        QHeaderView::section, QTableCornerButton::section {
            background-color: #240C10; color: #FFB3B3; border: 0px;
            border-bottom: 1px solid #4D1E23; border-right: 1px solid #3A151B;
            padding: 4px; font-weight: 600;
        }
        QTabWidget::pane { border: 1px solid #4D1E23; border-radius: 4px; }
        QTabBar::tab {
            background: #1A080B; color: #C99292; padding: 6px 10px;
            border: 1px solid #4D1E23; border-bottom: 0px; border-top-left-radius: 4px; border-top-right-radius: 4px;
            margin-right: 2px;
        }
        QTabBar::tab:selected { background: #361218; color: #FFFFFF; font-weight: 600; }
        QFrame#metricStrip, QFrame#hcSummaryBar {
            background-color: #1A080B; border: 1px solid #4D1E23; border-radius: 4px;
        }
        QFrame#warningBanner { background-color: #331014; border: 1px solid #C94141; border-radius: 4px; }
        QFrame#toolbarDivider { background-color: #4D1E23; max-width: 1px; min-width: 1px; margin: 3px 4px; }
        QLabel#phaseStatusBadge { padding: 2px 6px; border-radius: 4px; font-size: 8pt; background: #1D0A0D; border: 1px solid #4D1E23; }
        """
    return """
    QMainWindow, QWidget { background-color: #0B1220; color: #E2E8F0; font-family: 'Segoe UI'; font-size: 9pt; }
    QGroupBox {
        border: 0px; border-top: 1px solid #1E3150; margin-top: 10px; padding-top: 8px;
        font-weight: 600; color: #93C5FD;
    }
    QGroupBox::title { subcontrol-origin: margin; left: 2px; padding: 0 4px 0 0; }
    QPushButton {
        background-color: #14223B; border: 1px solid #263D63; border-radius: 4px;
        padding: 4px 9px; color: #E2E8F0;
    }
    QPushButton:hover { background-color: #1D3154; border-color: #38BDF8; }
    QPushButton:pressed { background-color: #0F1D33; }
    QPushButton:disabled { color: #52647D; border-color: #192842; }
    QPushButton:focus, QToolButton:focus { border: 2px solid #38BDF8; }
    QPushButton#primaryRunBtn {
        background-color: #059669; border: 1px solid #34D399; color: #FFFFFF;
        font-weight: 700; padding: 5px 12px;
    }
    QPushButton#primaryRunBtn:hover { background-color: #10B981; }
    QToolButton {
        background-color: #111C31; border: 1px solid #1E3150; border-radius: 4px;
        padding: 4px; color: #E2E8F0;
    }
    QToolButton:hover { background-color: #1B2D4D; border-color: #38BDF8; }
    QToolButton:checked { background-color: #0284C7; border: 1px solid #38BDF8; color: #FFFFFF; }
    QToolButton:disabled { color: #475569; border-color: #16233A; }
    QComboBox, QSpinBox, QDoubleSpinBox, QListWidget, QTableWidget, QTextEdit {
        background-color: #0F192D; border: 1px solid #1E3150; border-radius: 4px;
        color: #E2E8F0; padding: 2px 5px;
    }
    QHeaderView::section, QTableCornerButton::section {
        background-color: #14223B; color: #BAE6FD; border: 0px;
        border-bottom: 1px solid #1E3150; border-right: 1px solid #182946;
        padding: 4px; font-weight: 600;
    }
    QTabWidget::pane { border: 1px solid #1E3150; border-radius: 4px; }
    QTabBar::tab {
        background: #0F192D; color: #94A3B8; padding: 6px 10px;
        border: 1px solid #1E3150; border-bottom: 0px; border-top-left-radius: 4px; border-top-right-radius: 4px;
        margin-right: 2px;
    }
    QTabBar::tab:selected { background: #1A2E4D; color: #FFFFFF; font-weight: 600; }
    QFrame#metricStrip, QFrame#hcSummaryBar {
        background-color: #0F192D; border: 1px solid #1E3150; border-radius: 4px;
    }
    QFrame#warningBanner { background-color: #2B1C0A; border: 1px solid #D97706; border-radius: 4px; }
    QFrame#toolbarDivider { background-color: #1E3150; max-width: 1px; min-width: 1px; margin: 3px 4px; }
    QLabel#phaseStatusBadge { padding: 2px 6px; border-radius: 4px; font-size: 8pt; background: #111C31; border: 1px solid #1E3150; }
    """


class QuantitativeAnalysisWindow(QMainWindow):
    """Workspace terintegrasi Quantitative Hilal Analysis (Phase 1 + Phase 2 + Phase 3)."""

    def __init__(self, parent: QWidget | None = None, *, night_vision: bool = False) -> None:
        super().__init__(parent)
        self.setWindowTitle("HILALONE — Quantitative Hilal Analysis (Phase 1–3)")
        self.setMinimumSize(940, 580)
        from PySide6.QtGui import QGuiApplication

        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            init_w = max(940, min(avail.width() - 40, 1100))
            init_h = max(580, min(avail.height() - 40, 640))
            self.resize(init_w, init_h)
            self.move(
                avail.x() + max(0, (avail.width() - init_w) // 2),
                avail.y() + max(0, (avail.height() - init_h) // 2),
            )
        else:
            self.resize(1100, 640)

        self._night_vision: bool = bool(night_vision)
        self._snapshots: dict[SourceLayerKind, QuantitativeSourceSnapshot] = {}
        self._active_snapshot: QuantitativeSourceSnapshot | None = None
        self._ahd_bbox: tuple[float, float, float, float] | None = None

        self._roi_set = QuantitativeRoiSet()
        self._manual_mask: np.ndarray | None = None
        self._mask_undo_stack: list[np.ndarray | None] = []
        self._mask_redo_stack: list[np.ndarray | None] = []
        self._history_order: list[str] = []  # "ROI" | "MASK"
        self._redo_order: list[str] = []
        self._stroke_snapshot_taken: bool = False

        self._manual_endpoint_a: tuple[float, float] | None = None
        self._manual_endpoint_b: tuple[float, float] | None = None

        self._p1_result: PhotometricResult | None = None
        self._p2_result: Phase2Result | None = None
        self._p3_result: Phase3Result | None = None
        self._phase_states: dict[str, str] = {"P1": "IDLE", "P2": "IDLE", "P3": "IDLE"}

        self._request_counter: int = 0
        self._worker: QuantitativeAnalysisWorker | None = None

        self._tool_buttons: dict[CanvasTool, QToolButton] = {}
        self._icon_bindings: list[tuple[Any, str, int, bool]] = []  # (widget, icon_id, size, icon_only)
        self._overlay_buttons: dict[str, QToolButton] = {}

        self._build_ui()
        self._setup_shortcuts()
        self.set_night_vision(self._night_vision)
        self._refresh_phase_status_badges()

    # ------------------------------------------------------------------
    # Helper Registrasi Tombol Ikon Terpusat
    # ------------------------------------------------------------------
    def _make_icon_tool_btn(
        self,
        icon_id: str,
        *,
        checkable: bool = False,
        checked: bool = False,
        size: int = 18,
        btn_dim: int = 30,
        clicked: Any | None = None,
        toggled: Any | None = None,
    ) -> QToolButton:
        btn = QToolButton()
        btn.setCheckable(checkable)
        btn.setChecked(checked)
        btn.setFixedSize(btn_dim, btn_dim)
        btn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        apply_tool_button_spec(btn, icon_id, night_vision=self._night_vision, icon_size=size, icon_only=True)
        if clicked is not None:
            btn.clicked.connect(clicked)
        if toggled is not None:
            btn.toggled.connect(toggled)
        self._icon_bindings.append((btn, icon_id, size, True))
        return btn

    def _make_divider(self) -> QFrame:
        div = QFrame()
        div.setObjectName("toolbarDivider")
        div.setFixedHeight(22)
        return div

    # ------------------------------------------------------------------
    # Konstruksi UI Terpadu
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        root = QWidget(self)
        self.setCentralWidget(root)
        main_layout = QVBoxLayout(root)
        main_layout.setContentsMargins(8, 6, 8, 6)
        main_layout.setSpacing(6)

        # 1. Header Bar (Identitas Berkas, Kelas Data, Status Fase, Sumber, Aksi Primer)
        top_bar = QHBoxLayout()
        top_bar.setSpacing(6)

        self.lbl_file_info = QLabel("Belum ada citra aktif")
        self.lbl_file_info.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        self.lbl_file_info.setMinimumWidth(80)
        self.lbl_file_info.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        top_bar.addWidget(self.lbl_file_info, 1)

        self.lbl_domain_badge = QLabel("SOURCE: —")
        self.lbl_domain_badge.setStyleSheet(
            "padding: 2px 7px; border-radius: 4px; background-color: #16243D; color: #FBBF24; font-weight: 700; font-size: 8pt;"
        )
        top_bar.addWidget(self.lbl_domain_badge)

        # Strip Status Fase (FOTOMETRI | MORFOMETRI | GEOMETRI)
        self._phase_badge_labels: dict[str, QLabel] = {}
        for key, title in (("P1", "P1"), ("P2", "P2"), ("P3", "P3")):
            lbl = QLabel(f"{title}: Belum")
            lbl.setObjectName("phaseStatusBadge")
            lbl.setToolTip(f"Status komputasi {title} (Belum / Selesai / Stale)")
            self._phase_badge_labels[key] = lbl
            top_bar.addWidget(lbl)

        top_bar.addStretch(1)

        top_bar.addWidget(QLabel("Layer:"))
        self.cmb_source_layer = QComboBox()
        self.cmb_source_layer.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.cmb_source_layer.setMinimumContentsLength(10)
        self.cmb_source_layer.setMinimumWidth(120)
        self.cmb_source_layer.setToolTip("Pilih layer sumber citra ilmiah untuk pengukuran.")
        self.cmb_source_layer.setAccessibleName("Pemilih Layer Sumber Citra")
        self.cmb_source_layer.currentIndexChanged.connect(self._on_source_layer_changed)
        top_bar.addWidget(self.cmb_source_layer)

        top_bar.addWidget(QLabel("Kanal:"))
        self.cmb_channel = QComboBox()
        self.cmb_channel.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.cmb_channel.setMinimumContentsLength(6)
        self.cmb_channel.setMinimumWidth(78)
        self.cmb_channel.setToolTip("Pilih kanal analisis (Luminance, Red, Green, Blue, atau Mono).")
        self.cmb_channel.setAccessibleName("Pemilih Kanal Analisis")
        self.cmb_channel.currentIndexChanged.connect(self._on_channel_changed)
        top_bar.addWidget(self.cmb_channel)

        self.btn_seed_ahd = QPushButton("Seed AHD")
        apply_tool_button_spec(self.btn_seed_ahd, "seed-ahd", night_vision=self._night_vision, icon_size=16, icon_only=False)
        self._icon_bindings.append((self.btn_seed_ahd, "seed-ahd", 16, False))
        self.btn_seed_ahd.clicked.connect(self.seed_roi_from_ahd)
        top_bar.addWidget(self.btn_seed_ahd)

        self.btn_run_all = QPushButton("Jalankan Semua")
        self.btn_run_all.setObjectName("primaryRunBtn")
        apply_tool_button_spec(self.btn_run_all, "play", night_vision=self._night_vision, icon_size=15, icon_only=False)
        self._icon_bindings.append((self.btn_run_all, "play", 15, False))
        self.btn_run_all.clicked.connect(lambda: self.run_analysis("ALL"))
        top_bar.addWidget(self.btn_run_all)

        main_layout.addLayout(top_bar)

        # Warning banner untuk Display Domain / Class C / Class D
        self.warning_banner = QFrame()
        self.warning_banner.setObjectName("warningBanner")
        wb_lay = QHBoxLayout(self.warning_banner)
        wb_lay.setContentsMargins(8, 4, 8, 4)
        self.lbl_warning_banner = QLabel("")
        self.lbl_warning_banner.setWordWrap(True)
        wb_lay.addWidget(self.lbl_warning_banner)
        self.warning_banner.setVisible(False)
        main_layout.addWidget(self.warning_banner)

        # 2. Body Splitter: Kiri (Toolbar Ikon + Canvas + Overlay Ikon) | Kanan (Panel Analisis)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        main_layout.addWidget(self.splitter, 1)

        # --- KIRI: Compact Grouped Icon Toolbar + Canvas + Overlay Bar ---
        left_panel = QWidget()
        left_lay = QVBoxLayout(left_panel)
        left_lay.setContentsMargins(0, 0, 0, 0)
        left_lay.setSpacing(5)

        # Satu baris toolbar ikon bergrup yang rapi di 1280x720 & 1366x768
        tb_row = QHBoxLayout()
        tb_row.setSpacing(3)

        # Grup 1: Navigasi & Transformasi Viewer
        btn_pan = self._make_icon_tool_btn("move", checkable=True, checked=True, clicked=lambda: self._select_tool(CanvasTool.PAN))
        self._tool_buttons[CanvasTool.PAN] = btn_pan
        tb_row.addWidget(btn_pan)
        tb_row.addWidget(self._make_icon_tool_btn("zoom-in", clicked=lambda: self.canvas.zoom_by(1.25)))
        tb_row.addWidget(self._make_icon_tool_btn("zoom-out", clicked=lambda: self.canvas.zoom_by(0.8)))
        tb_row.addWidget(self._make_icon_tool_btn("fit-view", clicked=lambda: self.canvas.fit_to_window()))
        tb_row.addWidget(self._make_icon_tool_btn("zoom-1to1", clicked=lambda: self.canvas.zoom_one_to_one()))
        tb_row.addWidget(self._make_icon_tool_btn("rotate-ccw", clicked=lambda: self.canvas.rotate_ccw()))
        tb_row.addWidget(self._make_icon_tool_btn("rotate-cw", clicked=lambda: self.canvas.rotate_cw()))
        self.btn_flip_h = self._make_icon_tool_btn("flip-h", checkable=True, clicked=lambda: self.canvas.toggle_flip_h())
        self.btn_flip_v = self._make_icon_tool_btn("flip-v", checkable=True, clicked=lambda: self.canvas.toggle_flip_v())
        tb_row.addWidget(self.btn_flip_h)
        tb_row.addWidget(self.btn_flip_v)

        tb_row.addWidget(self._make_divider())

        # Grup 2: Alat ROI Fotometri (Phase 1)
        for tool, icon_id in (
            (CanvasTool.SIGNAL_POLYGON, "polygon-signal"),
            (CanvasTool.SIGNAL_RECT, "rect-signal"),
            (CanvasTool.BG_RECT, "rect-sky"),
            (CanvasTool.BG_POLYGON, "polygon-sky"),
        ):
            b = self._make_icon_tool_btn(icon_id, checkable=True, clicked=lambda _c=False, t=tool: self._select_tool(t))
            self._tool_buttons[tool] = b
            tb_row.addWidget(b)

        tb_row.addWidget(self._make_divider())

        # Grup 3: Alat Mask & Endpoint (Phase 2)
        for tool, icon_id in (
            (CanvasTool.MASK_BRUSH, "brush"),
            (CanvasTool.MASK_ERASER, "eraser"),
            (CanvasTool.PICK_ENDPOINT_A, "endpoint-a"),
            (CanvasTool.PICK_ENDPOINT_B, "endpoint-b"),
        ):
            b = self._make_icon_tool_btn(icon_id, checkable=True, clicked=lambda _c=False, t=tool: self._select_tool(t))
            self._tool_buttons[tool] = b
            tb_row.addWidget(b)

        self.spn_brush = QSpinBox()
        self.spn_brush.setRange(1, 60)
        self.spn_brush.setValue(6)
        self.spn_brush.setSuffix(" px")
        self.spn_brush.setFixedHeight(28)
        self.spn_brush.setFixedWidth(64)
        self.spn_brush.setToolTip("Ukuran Kuas — Atur jari-jari Mask Brush & Eraser dalam piksel.")
        self.spn_brush.setAccessibleName("Ukuran Kuas Mask")
        self.spn_brush.valueChanged.connect(lambda v: self.canvas.set_brush_radius(float(v)))
        tb_row.addWidget(self.spn_brush)

        tb_row.addWidget(self._make_divider())

        # Grup 4: Riwayat & Reset
        self.btn_undo = self._make_icon_tool_btn("undo", clicked=self._undo_last)
        self.btn_redo = self._make_icon_tool_btn("redo", clicked=self._redo_last)
        self.btn_reset_roi = self._make_icon_tool_btn("reset", clicked=self._reset_all_roi_confirmed)
        tb_row.addWidget(self.btn_undo)
        tb_row.addWidget(self.btn_redo)
        tb_row.addWidget(self.btn_reset_roi)

        tb_row.addStretch(1)

        # Toggle Collapse Panel Kanan
        self.btn_toggle_panel = self._make_icon_tool_btn(
            "panel-right",
            checkable=True,
            checked=True,
            toggled=self._toggle_right_panel,
        )
        tb_row.addWidget(self.btn_toggle_panel)
        left_lay.addLayout(tb_row)

        # Canvas utama
        self.canvas = QuantitativeCanvas()
        self.canvas.roi_created.connect(self._on_roi_created)
        self.canvas.mask_stroke.connect(self._on_mask_stroke)
        self.canvas.mask_stroke_finished.connect(self._on_mask_stroke_finished)
        self.canvas.endpoint_picked.connect(self._on_endpoint_picked)
        self.canvas.cursor_moved.connect(self._on_cursor_moved)
        self.canvas.tool_cancelled.connect(self._on_canvas_tool_cancelled)
        left_lay.addWidget(self.canvas, 1)

        # Baris Toggle Overlay berbasis Ikon (ringkas & anti-overflow)
        ov_row = QHBoxLayout()
        ov_row.setSpacing(4)
        lbl_ov = QLabel("Overlay:")
        lbl_ov.setStyleSheet("font-size: 8pt; opacity: 0.8;")
        ov_row.addWidget(lbl_ov)

        for key, icon_id, default in (
            ("roi", "layers", True),
            ("mask", "mask", True),
            ("contour", "contour", True),
            ("centerline", "centerline", True),
            ("cross_sections", "cross-section", True),
            ("circle_fit", "circle-fit", True),
            ("reference_180", "arc-180", True),
            ("chord_sagitta", "sagitta", True),
            ("curvature_heatmap", "heatmap", False),
            ("ellipse_fit", "ellipse-fit", False),
            ("tangents", "tangent", False),
        ):
            obtn = self._make_icon_tool_btn(
                icon_id,
                checkable=True,
                checked=default,
                size=16,
                btn_dim=26,
                toggled=lambda val, k=key: self.canvas.set_overlay_flag(k, val),
            )
            self._overlay_buttons[key] = obtn
            ov_row.addWidget(obtn)

        ov_row.addStretch(1)
        self.lbl_active_tool_hint = QLabel("Alat: Pan & Inspeksi")
        self.lbl_active_tool_hint.setStyleSheet("font-size: 8pt; opacity: 0.78;")
        self.lbl_active_tool_hint.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        ov_row.addWidget(self.lbl_active_tool_hint, 1)
        left_lay.addLayout(ov_row)

        self.splitter.addWidget(left_panel)

        # --- KANAN: Tabbed Control & Scientific Results ---
        self.tabs = QTabWidget()
        self.tabs.setMinimumWidth(370)
        self.tabs.addTab(self._build_phase1_tab(), "Fotometri")
        self.tabs.addTab(self._build_phase2_tab(), "Morfometri")
        self.tabs.addTab(self._build_phase3_tab(), "Geometri 180°")
        self.tabs.addTab(self._build_audit_export_tab(), "Audit && Ekspor")
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.splitter.addWidget(self.tabs)
        self.splitter.setSizes([690, 410])
        self.splitter.setStretchFactor(0, 65)
        self.splitter.setStretchFactor(1, 35)

        # Status bar
        sb = QStatusBar(self)
        self.setStatusBar(sb)
        self.lbl_cursor_status = QLabel("Koordinat: — | Nilai: —")
        self.lbl_cursor_status.setFont(QFont("Consolas", 8.5))
        sb.addWidget(self.lbl_cursor_status, 1)
        self.lbl_run_status = QLabel("Siap")
        sb.addPermanentWidget(self.lbl_run_status)

    def _setup_shortcuts(self) -> None:
        QShortcut(QKeySequence("F"), self, activated=self.canvas.fit_to_window)
        QShortcut(QKeySequence("Ctrl+Z"), self, activated=self._undo_last)
        QShortcut(QKeySequence("Ctrl+Y"), self, activated=self._redo_last)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self.export_full_bundle_dialog)
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=lambda: self.run_analysis("ALL"))
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, activated=self._cancel_active_tool)
        QShortcut(QKeySequence(Qt.Key.Key_Delete), self, activated=self._delete_selected_roi_if_focused)

    def _wrap_scroll(self, widget: QWidget) -> QScrollArea:
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.Shape.NoFrame)
        sc.setWidget(widget)
        return sc

    def _make_metric_cell(self, title: str, tooltip: str) -> tuple[QWidget, QLabel, QLabel]:
        cell = QWidget()
        cell.setToolTip(tooltip)
        lay = QVBoxLayout(cell)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(1)
        lbl_t = QLabel(title)
        lbl_t.setStyleSheet("font-size: 7.8pt; opacity: 0.78;")
        lbl_v = QLabel("—")
        lbl_v.setFont(QFont("Consolas", 10.5, QFont.Weight.Bold))
        lbl_s = QLabel("Belum dihitung")
        lbl_s.setStyleSheet("font-size: 7.5pt; opacity: 0.72;")
        lbl_s.setWordWrap(True)
        lay.addWidget(lbl_t)
        lay.addWidget(lbl_v)
        lay.addWidget(lbl_s)
        return cell, lbl_v, lbl_s

    def _build_phase1_tab(self) -> QScrollArea:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(6)

        # Strip Metrik Fotometri (1 permukaan hairline — bebas card soup)
        strip = QFrame()
        strip.setObjectName("metricStrip")
        grid = QGridLayout(strip)
        grid.setContentsMargins(2, 2, 2, 2)
        grid.setSpacing(0)
        c1, self.lbl_p1_lsnr, self.lbl_p1_lsnr_sub = self._make_metric_cell(
            "SNR Lokal",
            "Local SNR Estimate = (μ_s - μ_b) / σ_b. Mempertahankan tanda ±; NOT AVAILABLE bila σ_b = 0.",
        )
        c2, self.lbl_p1_isnr, self.lbl_p1_isnr_sub = self._make_metric_cell(
            "Integrated Photometric SNR",
            "Hanya aktif bila variance map atau gain + read noise eksplisit tersedia pada data linear ilmiah.",
        )
        c3, self.lbl_p1_cnr, self.lbl_p1_cnr_sub = self._make_metric_cell(
            "CNR",
            "Contrast-to-Noise Ratio = |μ_s - μ_b| / √(σ_s² + σ_b²).",
        )
        c4, self.lbl_p1_contrast, self.lbl_p1_contrast_sub = self._make_metric_cell(
            "Kontras (Rel / Weber)",
            "Relative Contrast dan Weber Contrast (Weber hanya aktif bila μ_b > 0 dan jauh dari nol).",
        )
        grid.addWidget(c1, 0, 0)
        grid.addWidget(c2, 0, 1)
        grid.addWidget(c3, 1, 0)
        grid.addWidget(c4, 1, 1)
        lay.addWidget(strip)

        # ROI List & Controls
        roi_box = QGroupBox("ROI Fotometri (Signal && Multi-Background)")
        roi_lay = QVBoxLayout(roi_box)
        roi_lay.setSpacing(4)
        self.list_rois = QListWidget()
        self.list_rois.setMaximumHeight(82)
        self.list_rois.setAccessibleName("Daftar Region ROI")
        roi_lay.addWidget(self.list_rois)
        rbtns = QHBoxLayout()
        btn_rm = QPushButton("Hapus Region")
        btn_rm.setToolTip("Hapus Signal atau Background ROI yang sedang dipilih pada daftar. [Delete]")
        btn_rm.clicked.connect(self._remove_selected_roi)
        self.btn_auto_bg = QPushButton("Auto Sky (B1–B4)")
        apply_tool_button_spec(self.btn_auto_bg, "auto-sky", night_vision=self._night_vision, icon_size=15, icon_only=False)
        self._icon_bindings.append((self.btn_auto_bg, "auto-sky", 15, False))
        self.btn_auto_bg.clicked.connect(self._auto_add_sky_patches)
        rbtns.addWidget(btn_rm)
        rbtns.addWidget(self.btn_auto_bg)
        roi_lay.addLayout(rbtns)
        lay.addWidget(roi_box)

        # Parameter Fotometri
        cfg_box = QGroupBox("Pengaturan Statistik && Sigma Clipping")
        form = QFormLayout(cfg_box)
        form.setSpacing(4)
        self.cmb_bg_est = QComboBox()
        self.cmb_bg_est.addItem("Median (Robust)", BackgroundEstimator.MEDIAN)
        self.cmb_bg_est.addItem("Mean", BackgroundEstimator.MEAN)
        form.addRow("Estimator Background:", self.cmb_bg_est)

        self.cmb_noise_est = QComboBox()
        self.cmb_noise_est.addItem("MAD (1.4826 × MAD)", NoiseEstimator.MAD)
        self.cmb_noise_est.addItem("Standard Deviation", NoiseEstimator.STD)
        form.addRow("Estimator Noise (σ_b):", self.cmb_noise_est)

        self.cmb_mbg_mode = QComboBox()
        self.cmb_mbg_mode.addItem("Median of Medians (Multi-BG)", MultiBackgroundMode.MEDIAN_OF_MEDIANS)
        self.cmb_mbg_mode.addItem("Pooled Robust", MultiBackgroundMode.POOLED_ROBUST)
        form.addRow("Gabungan Multi-BG:", self.cmb_mbg_mode)

        clip_row = QHBoxLayout()
        self.chk_sigma_clip = QCheckBox("Sigma Clipping")
        self.chk_sigma_clip.setChecked(True)
        self.spn_clip_sigma = QDoubleSpinBox()
        self.spn_clip_sigma.setRange(1.0, 10.0)
        self.spn_clip_sigma.setSingleStep(0.5)
        self.spn_clip_sigma.setValue(3.0)
        self.spn_clip_sigma.setSuffix(" σ")
        clip_row.addWidget(self.chk_sigma_clip)
        clip_row.addWidget(self.spn_clip_sigma)
        form.addRow("Outlier Rejection:", clip_row)

        btn_p1 = QPushButton("Hitung Phase 1 (Fotometri)")
        btn_p1.clicked.connect(lambda: self.run_analysis("PHASE1"))
        form.addRow(btn_p1)
        lay.addWidget(cfg_box)

        # Table Region Stats
        self.tbl_p1 = QTableWidget(0, 7)
        self.tbl_p1.setHorizontalHeaderLabels(["Region", "Used px", "Mean", "Median", "σ_MAD", "Std", "Clip/Sat"])
        self.tbl_p1.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_p1.setMinimumHeight(125)
        self.tbl_p1.setFont(QFont("Consolas", 8.5))
        lay.addWidget(self.tbl_p1)

        # Histogram Chart
        self.chart_hist = PhotometricHistogramChart()
        lay.addWidget(self.chart_hist)
        lay.addStretch(1)
        return self._wrap_scroll(w)

    def _build_phase2_tab(self) -> QScrollArea:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(6)

        seg_box = QGroupBox("Segmentasi Terverifikasi && Pengaturan Morfometri")
        form = QFormLayout(seg_box)
        form.setSpacing(4)

        self.cmb_seg_method = QComboBox()
        for label, val in (
            ("Background-Relative (B ± k·σ_b)", SegmentationMethod.BACKGROUND_RELATIVE),
            ("Assisted (Phase 1 ROI + BG)", SegmentationMethod.ASSISTED),
            ("Otsu Threshold", SegmentationMethod.OTSU),
            ("Global Threshold", SegmentationMethod.GLOBAL_THRESHOLD),
            ("Adaptive Local Threshold", SegmentationMethod.ADAPTIVE_LOCAL),
            ("Manual Mask (Brush/Eraser)", SegmentationMethod.MANUAL),
        ):
            self.cmb_seg_method.addItem(label, val)
        form.addRow("Metode Segmentasi:", self.cmb_seg_method)

        self.cmb_polarity = QComboBox()
        self.cmb_polarity.addItem("Lebih Terang dari Langit", SignalPolarity.BRIGHTER_THAN_BG)
        self.cmb_polarity.addItem("Lebih Gelap dari Langit", SignalPolarity.DARKER_THAN_BG)
        self.cmb_polarity.addItem("Rentang Manual", SignalPolarity.MANUAL_RANGE)
        form.addRow("Polaritas Sinyal:", self.cmb_polarity)

        self.spn_k_sigma = QDoubleSpinBox()
        self.spn_k_sigma.setRange(0.2, 20.0)
        self.spn_k_sigma.setSingleStep(0.25)
        self.spn_k_sigma.setValue(2.5)
        self.spn_k_sigma.setSuffix(" σ_b")
        form.addRow("Faktor k (B ± k·σ_b):", self.spn_k_sigma)

        self.spn_cs_step = QDoubleSpinBox()
        self.spn_cs_step.setRange(0.5, 25.0)
        self.spn_cs_step.setSingleStep(0.5)
        self.spn_cs_step.setValue(2.0)
        self.spn_cs_step.setSuffix(" px")
        form.addRow("Interval Irisan:", self.spn_cs_step)

        self.spn_guard_pct = QDoubleSpinBox()
        self.spn_guard_pct.setRange(0.0, 35.0)
        self.spn_guard_pct.setValue(5.0)
        self.spn_guard_pct.setSuffix(" %")
        form.addRow("Endpoint Guard:", self.spn_guard_pct)

        # Kalibrasi Skala Piksel Opsional
        cal_row = QHBoxLayout()
        self.chk_cal_enable = QCheckBox("Skala:")
        self.cmb_cal_unit = QComboBox()
        for u in (CalibrationUnit.ARCSEC, CalibrationUnit.ARCMIN, CalibrationUnit.MM):
            self.cmb_cal_unit.addItem(u.value, u)
        self.spn_cal_x = QDoubleSpinBox()
        self.spn_cal_x.setRange(0.0001, 10000.0)
        self.spn_cal_x.setDecimals(4)
        self.spn_cal_x.setValue(1.0)
        self.spn_cal_y = QDoubleSpinBox()
        self.spn_cal_y.setRange(0.0001, 10000.0)
        self.spn_cal_y.setDecimals(4)
        self.spn_cal_y.setValue(1.0)
        cal_row.addWidget(self.chk_cal_enable)
        cal_row.addWidget(self.cmb_cal_unit)
        cal_row.addWidget(QLabel("X:"))
        cal_row.addWidget(self.spn_cal_x)
        cal_row.addWidget(QLabel("Y:"))
        cal_row.addWidget(self.spn_cal_y)
        form.addRow(cal_row)

        act_row = QHBoxLayout()
        btn_p2 = QPushButton("Hitung Phase 2")
        btn_p2.clicked.connect(lambda: self.run_analysis("PHASE2"))
        btn_clr_ep = QPushButton("Reset Ujung")
        btn_clr_ep.setToolTip("Kembalikan pemilihan Endpoint A & B ke deteksi otomatis.")
        btn_clr_ep.clicked.connect(self._clear_manual_endpoints)
        btn_clr_mask = QPushButton("Hapus Mask")
        btn_clr_mask.setToolTip("Hapus mask manual hasil Mask Brush / Eraser.")
        btn_clr_mask.clicked.connect(self._clear_manual_mask)
        act_row.addWidget(btn_p2)
        act_row.addWidget(btn_clr_ep)
        act_row.addWidget(btn_clr_mask)
        form.addRow(act_row)
        lay.addWidget(seg_box)

        # Tabel Hasil Morfometri
        self.tbl_p2 = QTableWidget(0, 3)
        self.tbl_p2.setHorizontalHeaderLabels(["Parameter Morfometri", "Nilai (px)", "Terkalibrasi / Info"])
        self.tbl_p2.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_p2.setMinimumHeight(200)
        self.tbl_p2.setFont(QFont("Consolas", 8.5))
        lay.addWidget(self.tbl_p2)

        # Grafik Profil Ketebalan Interaktif
        self.chart_thickness = ThicknessProfileChart()
        self.chart_thickness.sample_clicked.connect(self.canvas.set_selected_cross_section)
        lay.addWidget(self.chart_thickness)
        lay.addStretch(1)
        return self._wrap_scroll(w)

    def _build_phase3_tab(self) -> QScrollArea:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(6)

        # Panel Ringkas Klasifikasi Setengah Lingkaran (180°) — 1px hairline
        self.hc_card = QFrame()
        self.hc_card.setObjectName("hcSummaryBar")
        hc_lay = QVBoxLayout(self.hc_card)
        hc_lay.setContentsMargins(10, 8, 10, 8)
        hc_lay.setSpacing(3)
        self.lbl_hc_title = QLabel("ANALISIS SETENGAH LINGKARAN — IMAGE-PLANE ARC GEOMETRY")
        self.lbl_hc_title.setStyleSheet("font-size: 7.8pt; font-weight: 700; opacity: 0.85;")
        self.lbl_hc_class = QLabel("Belum dihitung")
        self.lbl_hc_class.setFont(QFont("Consolas", 12, QFont.Weight.Bold))
        self.lbl_hc_detail = QLabel("Jalankan Phase 2 & Phase 3 untuk mengevaluasi kelengkungan busur.")
        self.lbl_hc_detail.setWordWrap(True)
        self.lbl_hc_disclaimer = QLabel(
            "Catatan Ilmiah: Sudut busur & klasifikasi 180° diukur pada bidang citra 2D — "
            "BUKAN sudut fase bulan astronomis (lunar phase angle)."
        )
        self.lbl_hc_disclaimer.setStyleSheet("font-size: 7.6pt; color: #F59E0B;")
        self.lbl_hc_disclaimer.setWordWrap(True)
        hc_lay.addWidget(self.lbl_hc_title)
        hc_lay.addWidget(self.lbl_hc_class)
        hc_lay.addWidget(self.lbl_hc_detail)
        hc_lay.addWidget(self.lbl_hc_disclaimer)
        lay.addWidget(self.hc_card)

        # Kontrol Phase 3
        p3_box = QGroupBox("Pengaturan Circle/Ellipse Fitting && Kelengkungan")
        form = QFormLayout(p3_box)
        form.setSpacing(4)

        self.cmb_smoothing = QComboBox()
        self.cmb_smoothing.addItem("None (Raw Centerline)", SmoothingMode.NONE)
        self.cmb_smoothing.addItem("Light Smoothing", SmoothingMode.LIGHT)
        self.cmb_smoothing.addItem("Moderate Smoothing", SmoothingMode.MODERATE)
        self.cmb_smoothing.setCurrentIndex(1)
        form.addRow("Smoothing Centerline:", self.cmb_smoothing)

        self.cmb_loss = QComboBox()
        self.cmb_loss.addItem("Soft-L1 (Robust Outlier)", RobustLossType.SOFT_L1)
        self.cmb_loss.addItem("Huber (Moderate Robust)", RobustLossType.HUBER)
        self.cmb_loss.addItem("Linear (Standard L2)", RobustLossType.LINEAR)
        form.addRow("Loss Circle Fitting:", self.cmb_loss)

        self.spn_180_tol = QDoubleSpinBox()
        self.spn_180_tol.setRange(0.5, 20.0)
        self.spn_180_tol.setValue(5.0)
        self.spn_180_tol.setSuffix(" °")
        form.addRow("Toleransi 180° (±):", self.spn_180_tol)

        btn_p3 = QPushButton("Hitung Phase 3 (Geometri && Kelengkungan)")
        btn_p3.clicked.connect(lambda: self.run_analysis("PHASE3"))
        form.addRow(btn_p3)
        lay.addWidget(p3_box)

        # Tabel Hasil Geometri
        self.tbl_p3 = QTableWidget(0, 3)
        self.tbl_p3.setHorizontalHeaderLabels(["Parameter Geometri", "Nilai", "Kriteria / Keterangan"])
        self.tbl_p3.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_p3.setMinimumHeight(200)
        self.tbl_p3.setFont(QFont("Consolas", 8.5))
        lay.addWidget(self.tbl_p3)

        # Grafik Kelengkungan & Residual
        self.chart_curvature = CurvatureResidualChart()
        lay.addWidget(self.chart_curvature)
        lay.addStretch(1)
        return self._wrap_scroll(w)

    def _build_audit_export_tab(self) -> QScrollArea:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(6)

        exp_box = QGroupBox("Ekspor Hasil Ilmiah (CSV, JSON, PNG, SVG)")
        exp_lay = QGridLayout(exp_box)
        exp_lay.setSpacing(5)
        self.btn_export_bundle = QPushButton("Ekspor Paket Lengkap (Phase 1–3) ke Folder...")
        self.btn_export_bundle.setObjectName("primaryRunBtn")
        apply_tool_button_spec(self.btn_export_bundle, "download", night_vision=self._night_vision, icon_size=16, icon_only=False)
        self._icon_bindings.append((self.btn_export_bundle, "download", 16, False))
        self.btn_export_bundle.clicked.connect(self.export_full_bundle_dialog)
        exp_lay.addWidget(self.btn_export_bundle, 0, 0, 1, 2)

        for idx, (label, cb) in enumerate((
            ("Phase 1 CSV", lambda: self._export_single("p1_csv")),
            ("Phase 1 JSON", lambda: self._export_single("p1_json")),
            ("Phase 2 CSV", lambda: self._export_single("p2_csv")),
            ("Phase 2 Mask PNG", lambda: self._export_single("p2_mask")),
            ("Phase 3 CSV", lambda: self._export_single("p3_csv")),
            ("Phase 3 Vector SVG", lambda: self._export_single("p3_svg")),
        )):
            b = QPushButton(label)
            b.clicked.connect(cb)
            exp_lay.addWidget(b, 1 + idx // 2, idx % 2)
        lay.addWidget(exp_box)

        warn_box = QGroupBox("Peringatan Integritas Data && Dokumentasi Rumus")
        wl = QVBoxLayout(warn_box)
        self.txt_audit = QTextEdit()
        self.txt_audit.setReadOnly(True)
        self.txt_audit.setFont(QFont("Consolas", 8.5))
        self.txt_audit.setMinimumHeight(300)
        wl.addWidget(self.txt_audit)
        lay.addWidget(warn_box, 1)
        return self._wrap_scroll(w)

    # ------------------------------------------------------------------
    # State Fase (IDLE / VALID / STALE) & Konteks Panel
    # ------------------------------------------------------------------
    def _mark_phases_stale(self, phases: tuple[str, ...]) -> None:
        changed = False
        for ph in phases:
            if self._phase_states.get(ph) == "VALID":
                self._phase_states[ph] = "STALE"
                changed = True
        if changed:
            self._refresh_phase_status_badges()

    def _refresh_phase_status_badges(self) -> None:
        text_map = {"IDLE": "Belum", "VALID": "Selesai", "STALE": "Stale"}
        for key, lbl in self._phase_badge_labels.items():
            st = self._phase_states.get(key, "IDLE")
            lbl.setText(f"{key}: {text_map.get(st, st)}")
            if st == "VALID":
                col = "#FCA5A5" if self._night_vision else "#4ADE80"
            elif st == "STALE":
                col = "#FDBA74" if self._night_vision else "#F59E0B"
            else:
                col = "#B88484" if self._night_vision else "#94A3B8"
            lbl.setStyleSheet(
                f"padding: 2px 6px; border-radius: 4px; font-size: 8pt; font-weight: 600; color: {col};"
            )

    def _toggle_right_panel(self, visible: bool) -> None:
        self.tabs.setVisible(bool(visible))

    def _on_tab_changed(self, idx: int) -> None:
        # Tampilkan spinbox ukuran kuas khususnya saat di Phase 2 atau saat tool kuas aktif
        in_p2 = idx == 1 or self.canvas._tool in (CanvasTool.MASK_BRUSH, CanvasTool.MASK_ERASER)
        self.spn_brush.setVisible(in_p2)

    def _on_channel_changed(self, _index: int) -> None:
        self._mark_phases_stale(("P1", "P2", "P3"))

    # ------------------------------------------------------------------
    # Integrasi Tema & Data Sumber dari MainWindow
    # ------------------------------------------------------------------
    def set_night_vision(self, enabled: bool) -> None:
        self._night_vision = bool(enabled)
        self.setStyleSheet(_build_stylesheet(self._night_vision))
        for widget, icon_id, size, _icon_only in self._icon_bindings:
            widget.setIcon(render_svg_qicon(icon_id, night_vision=self._night_vision, size=size))
            widget.setIconSize(QSize(size, size))
        self.canvas.set_night_vision(self._night_vision)
        self.chart_hist.set_night_vision(self._night_vision)
        self.chart_thickness.set_night_vision(self._night_vision)
        self.chart_curvature.set_night_vision(self._night_vision)
        self._refresh_phase_status_badges()

    def set_source_snapshots(
        self,
        snapshots: dict[SourceLayerKind, QuantitativeSourceSnapshot],
        *,
        preferred_layer: SourceLayerKind | None = None,
        ahd_bbox: tuple[float, float, float, float] | None = None,
    ) -> None:
        """Memperbarui daftar layer sumber non-destruktif yang tersedia dari MainWindow."""
        self._snapshots = dict(snapshots)
        self._ahd_bbox = ahd_bbox
        self.canvas.set_ahd_bbox(ahd_bbox)
        self.btn_seed_ahd.setEnabled(ahd_bbox is not None)
        if ahd_bbox is not None:
            self.btn_seed_ahd.setToolTip("Isi Signal ROI (S1) & Sky Background otomatis dari bounding box AHD aktif.")
        else:
            self.btn_seed_ahd.setToolTip("Aktifkan AHD pada jendela utama hingga kandidat terdeteksi untuk menggunakan Seed AHD.")

        self.cmb_source_layer.blockSignals(True)
        self.cmb_source_layer.clear()
        priority = (
            SourceLayerKind.LINEAR_SCIENTIFIC,
            SourceLayerKind.CALIBRATED_SCIENTIFIC,
            SourceLayerKind.STACKED_SCIENTIFIC,
            SourceLayerKind.ORIGINAL_SCIENTIFIC,
            SourceLayerKind.ENHANCED_PROCESSED,
            SourceLayerKind.FINAL_DISPLAY,
        )
        labels = {
            SourceLayerKind.LINEAR_SCIENTIFIC: "Linear Scientific (Disarankan)",
            SourceLayerKind.CALIBRATED_SCIENTIFIC: "Calibrated Scientific",
            SourceLayerKind.STACKED_SCIENTIFIC: "Stacked Scientific",
            SourceLayerKind.ORIGINAL_SCIENTIFIC: "Original Source",
            SourceLayerKind.ENHANCED_PROCESSED: "Enhanced (Processed)",
            SourceLayerKind.FINAL_DISPLAY: "Final Display (Display Domain)",
        }
        chosen_idx = 0
        for kind in priority:
            if kind in self._snapshots:
                idx = self.cmb_source_layer.count()
                self.cmb_source_layer.addItem(labels[kind], kind)
                if preferred_layer == kind:
                    chosen_idx = idx
        self.cmb_source_layer.setCurrentIndex(chosen_idx)
        self.cmb_source_layer.blockSignals(False)

        if self.cmb_source_layer.count() > 0:
            raw_k = self.cmb_source_layer.currentData()
            k = raw_k if isinstance(raw_k, SourceLayerKind) else SourceLayerKind(str(raw_k))
            self._activate_snapshot(k)

    def _on_source_layer_changed(self, _index: int) -> None:
        raw = self.cmb_source_layer.currentData()
        if raw is None:
            return
        try:
            kind = raw if isinstance(raw, SourceLayerKind) else SourceLayerKind(str(raw))
        except ValueError:
            return
        if kind in self._snapshots:
            self._activate_snapshot(kind)
            self._mark_phases_stale(("P1", "P2", "P3"))

    def _activate_snapshot(self, kind: SourceLayerKind) -> None:
        snap = self._snapshots.get(kind)
        if snap is None:
            return
        old_size = (self._active_snapshot.width, self._active_snapshot.height) if self._active_snapshot else None
        self._active_snapshot = snap
        size_same = old_size == (snap.width, snap.height)

        self.lbl_file_info.setText(f"{snap.filename} ({snap.width}×{snap.height} px, {snap.dtype_str})")
        self.lbl_domain_badge.setText(f"{snap.source_domain.value} | {snap.data_class.name}")

        if snap.data_class in (DataQualityClass.CLASS_C, DataQualityClass.CLASS_D):
            self.warning_banner.setVisible(True)
            self.lbl_warning_banner.setText(
                f"PERINGATAN INTEGRITAS DATA ({snap.data_class.value}): "
                + (" ".join(snap.warnings) if snap.warnings else "Pengukuran pada domain tampilan bersifat relatif.")
            )
        else:
            self.warning_banner.setVisible(False)

        prev_ch = self.cmb_channel.currentData()
        self.cmb_channel.blockSignals(True)
        self.cmb_channel.clear()
        for ch in snap.available_channels():
            self.cmb_channel.addItem(ch.value, ch)
        for i in range(self.cmb_channel.count()):
            if self.cmb_channel.itemData(i) == prev_ch:
                self.cmb_channel.setCurrentIndex(i)
                break
        self.cmb_channel.blockSignals(False)

        self.canvas.set_source_image(snap.data, preserve_view=size_same)
        if not size_same:
            self._roi_set.reset()
            self._manual_mask = None
            self._mask_undo_stack.clear()
            self._mask_redo_stack.clear()
            self._history_order.clear()
            self._redo_order.clear()
            self._manual_endpoint_a = None
            self._manual_endpoint_b = None
            self._p1_result = None
            self._p2_result = None
            self._p3_result = None
            self._phase_states = {"P1": "IDLE", "P2": "IDLE", "P3": "IDLE"}
            self.canvas.set_roi_set(self._roi_set)
            self.canvas.set_manual_mask(None)
            self.canvas.set_phase2_result(None)
            self.canvas.set_phase3_result(None)
            self._refresh_roi_list()
            self._refresh_phase_status_badges()

    # ------------------------------------------------------------------
    # Interaksi Canvas, ROI, Mask & Unified Undo/Redo
    # ------------------------------------------------------------------
    def _select_tool(self, tool: CanvasTool) -> None:
        for t, btn in self._tool_buttons.items():
            btn.setChecked(t == tool)
        self.canvas.set_tool(tool)
        if tool in (CanvasTool.MASK_BRUSH, CanvasTool.MASK_ERASER):
            self.spn_brush.setVisible(True)
        tool_names = {
            CanvasTool.PAN: "Pan & Inspeksi",
            CanvasTool.SIGNAL_POLYGON: "Signal Polygon (klik kanan / ganda untuk tutup; Esc batal)",
            CanvasTool.SIGNAL_RECT: "Signal Rectangle (seret di sekitar sabit)",
            CanvasTool.BG_RECT: "Sky Background Rect (seret di langit bersih)",
            CanvasTool.BG_POLYGON: "Sky Background Polygon (klik kanan untuk tutup)",
            CanvasTool.MASK_BRUSH: "Mask Brush (lukis area sabit; Ctrl+Z undo)",
            CanvasTool.MASK_ERASER: "Mask Eraser (hapus noise dari mask; Ctrl+Z undo)",
            CanvasTool.PICK_ENDPOINT_A: "Pilih Ujung A (klik pada ujung tanduk 1)",
            CanvasTool.PICK_ENDPOINT_B: "Pilih Ujung B (klik pada ujung tanduk 2)",
        }
        self.lbl_active_tool_hint.setText(f"Alat: {tool_names.get(tool, tool.value)}")

    def _cancel_active_tool(self) -> None:
        self.canvas._poly_points_img.clear()
        self.canvas._dragging = False
        self._select_tool(CanvasTool.PAN)
        self.canvas.update()

    def _on_canvas_tool_cancelled(self) -> None:
        self._select_tool(CanvasTool.PAN)

    def _on_roi_created(self, roi: RoiRegion) -> None:
        if roi.kind == RoiKind.SIGNAL:
            self._roi_set.set_signal_roi(roi)
        else:
            self._roi_set.add_background_roi(roi)
        self._history_order.append("ROI")
        self._redo_order.clear()
        self.canvas.set_roi_set(self._roi_set)
        self._refresh_roi_list()
        self._mark_phases_stale(("P1", "P2", "P3"))

    def _on_mask_stroke(self, ix: float, iy: float, radius: float, erase: bool) -> None:
        if self._active_snapshot is None:
            return
        h, w = self._active_snapshot.height, self._active_snapshot.width
        if not self._stroke_snapshot_taken:
            self._mask_undo_stack.append(self._manual_mask.copy() if self._manual_mask is not None else None)
            if len(self._mask_undo_stack) > 30:
                self._mask_undo_stack.pop(0)
            self._mask_redo_stack.clear()
            self._history_order.append("MASK")
            self._redo_order.clear()
            self._stroke_snapshot_taken = True

        if self._manual_mask is None or self._manual_mask.shape != (h, w):
            if self._p2_result is not None and self._p2_result.primary_mask.shape == (h, w):
                self._manual_mask = self._p2_result.primary_mask.copy()
            else:
                self._manual_mask = np.zeros((h, w), dtype=bool)
        self._manual_mask = edit_mask_brush(self._manual_mask, (ix, iy), radius, erase=erase)
        self.canvas.set_manual_mask(self._manual_mask)
        for i in range(self.cmb_seg_method.count()):
            if self.cmb_seg_method.itemData(i) == SegmentationMethod.MANUAL:
                self.cmb_seg_method.setCurrentIndex(i)
                break
        self._mark_phases_stale(("P2", "P3"))

    def _on_mask_stroke_finished(self) -> None:
        self._stroke_snapshot_taken = False

    def _on_endpoint_picked(self, which: str, ix: float, iy: float) -> None:
        if which == "A":
            self._manual_endpoint_a = (ix, iy)
            self.lbl_run_status.setText(f"Endpoint A diatur ke ({ix:.1f}, {iy:.1f})")
        else:
            self._manual_endpoint_b = (ix, iy)
            self.lbl_run_status.setText(f"Endpoint B diatur ke ({ix:.1f}, {iy:.1f})")
        self._mark_phases_stale(("P2", "P3"))
        self._select_tool(CanvasTool.PAN)

    def _on_cursor_moved(self, ix: float, iy: float) -> None:
        if self._active_snapshot is None:
            return
        x, y = int(round(ix)), int(round(iy))
        if 0 <= x < self._active_snapshot.width and 0 <= y < self._active_snapshot.height:
            val = self._active_snapshot.data[y, x]
            if isinstance(val, np.ndarray):
                val_txt = ", ".join(f"{float(v):.4g}" for v in val[:3])
            else:
                val_txt = f"{float(val):.4g}"
            self.lbl_cursor_status.setText(f"Koordinat sumber: ({x}, {y}) px | Nilai: {val_txt}")
        else:
            self.lbl_cursor_status.setText("Koordinat: di luar citra")

    def _refresh_roi_list(self) -> None:
        self.list_rois.clear()
        if self._roi_set.signal_roi is not None:
            r = self._roi_set.signal_roi
            it = QListWidgetItem(f"[SIGNAL] {r.region_id} — {r.shape_type.value}")
            it.setData(Qt.ItemDataRole.UserRole, r.region_id)
            self.list_rois.addItem(it)
        for bg in self._roi_set.background_rois:
            it = QListWidgetItem(f"[SKY BG] {bg.region_id} — {bg.shape_type.value}")
            it.setData(Qt.ItemDataRole.UserRole, bg.region_id)
            self.list_rois.addItem(it)

    def _remove_selected_roi(self) -> None:
        it = self.list_rois.currentItem()
        if it is None:
            return
        rid = str(it.data(Qt.ItemDataRole.UserRole) or "")
        if self._roi_set.remove_region(rid):
            self._history_order.append("ROI")
            self._redo_order.clear()
            self.canvas.set_roi_set(self._roi_set)
            self._refresh_roi_list()
            self._mark_phases_stale(("P1", "P2", "P3"))

    def _delete_selected_roi_if_focused(self) -> None:
        if self.list_rois.hasFocus() and self.list_rois.currentItem() is not None:
            self._remove_selected_roi()

    def _undo_last(self) -> None:
        if self._history_order:
            kind = self._history_order.pop()
            if kind == "MASK" and self._mask_undo_stack:
                self._mask_redo_stack.append(self._manual_mask.copy() if self._manual_mask is not None else None)
                self._manual_mask = self._mask_undo_stack.pop()
                self._redo_order.append("MASK")
                self.canvas.set_manual_mask(self._manual_mask)
                self._mark_phases_stale(("P2", "P3"))
                return
            if kind == "ROI" and self._roi_set.undo():
                self._redo_order.append("ROI")
                self.canvas.set_roi_set(self._roi_set)
                self._refresh_roi_list()
                self._mark_phases_stale(("P1", "P2", "P3"))
                return
        # Fallback ke ROI undo langsung
        if self._roi_set.undo():
            self.canvas.set_roi_set(self._roi_set)
            self._refresh_roi_list()
            self._mark_phases_stale(("P1", "P2", "P3"))

    def _redo_last(self) -> None:
        if self._redo_order:
            kind = self._redo_order.pop()
            if kind == "MASK" and self._mask_redo_stack:
                self._mask_undo_stack.append(self._manual_mask.copy() if self._manual_mask is not None else None)
                self._manual_mask = self._mask_redo_stack.pop()
                self._history_order.append("MASK")
                self.canvas.set_manual_mask(self._manual_mask)
                self._mark_phases_stale(("P2", "P3"))
                return
            if kind == "ROI" and self._roi_set.redo():
                self._history_order.append("ROI")
                self.canvas.set_roi_set(self._roi_set)
                self._refresh_roi_list()
                self._mark_phases_stale(("P1", "P2", "P3"))
                return
        if self._roi_set.redo():
            self.canvas.set_roi_set(self._roi_set)
            self._refresh_roi_list()
            self._mark_phases_stale(("P1", "P2", "P3"))

    def _reset_all_roi_confirmed(self) -> None:
        has_any = self._roi_set.signal_roi is not None or bool(self._roi_set.background_rois)
        if not has_any:
            return
        if self.isVisible() and "PYTEST_CURRENT_TEST" not in os.environ:
            ans = QMessageBox.question(
                self,
                "Konfirmasi Reset ROI",
                "Hapus seluruh Signal ROI dan Background ROI dari workspace? (Dapat dibatalkan dengan Ctrl+Z.)",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if ans != QMessageBox.StandardButton.Yes:
                return
        self._roi_set.reset()
        self._history_order.append("ROI")
        self._redo_order.clear()
        self.canvas.set_roi_set(self._roi_set)
        self._refresh_roi_list()
        self._mark_phases_stale(("P1", "P2", "P3"))

    def _clear_manual_endpoints(self) -> None:
        self._manual_endpoint_a = None
        self._manual_endpoint_b = None
        self._mark_phases_stale(("P2", "P3"))
        self.lbl_run_status.setText("Endpoint manual direset ke deteksi otomatis.")

    def _clear_manual_mask(self) -> None:
        if self._manual_mask is not None:
            self._mask_undo_stack.append(self._manual_mask.copy())
            self._history_order.append("MASK")
            self._redo_order.clear()
        self._manual_mask = None
        self.canvas.set_manual_mask(None)
        self._mark_phases_stale(("P2", "P3"))
        self.lbl_run_status.setText("Mask manual dibersihkan.")

    def update_ahd_bbox(self, ahd_bbox: tuple[float, float, float, float] | None) -> None:
        """Memperbarui bounding box AHD secara langsung saat AHD selesai mendeteksi di jendela utama."""
        self._ahd_bbox = ahd_bbox
        self.canvas.set_ahd_bbox(ahd_bbox)
        self.btn_seed_ahd.setEnabled(ahd_bbox is not None)
        if ahd_bbox is not None:
            self.btn_seed_ahd.setToolTip("Isi Signal ROI (S1) & Sky Background otomatis dari bounding box AHD aktif.")
        else:
            self.btn_seed_ahd.setToolTip("Aktifkan AHD pada jendela utama hingga kandidat terdeteksi untuk menggunakan Seed AHD.")

    def seed_roi_from_ahd(self) -> None:
        """Mengisi Signal ROI kerja awal dari bounding box AHD + menambahkan sky patches di sekitarnya."""
        if self._active_snapshot is None or self._ahd_bbox is None:
            return
        x1, y1, x2, y2 = self._ahd_bbox
        pad = 6.0
        w, h = float(self._active_snapshot.width), float(self._active_snapshot.height)
        rx = max(0.0, x1 - pad)
        ry = max(0.0, y1 - pad)
        rw = min(w - rx, (x2 - x1) + 2.0 * pad)
        rh = min(h - ry, (y2 - y1) + 2.0 * pad)
        self._roi_set.set_signal_roi(
            RoiRegion(
                region_id="S1",
                kind=RoiKind.SIGNAL,
                shape_type=RoiShapeType.RECTANGLE,
                rect=(rx, ry, rw, rh),
                label="Signal ROI (AHD Seed)",
            )
        )
        self._history_order.append("ROI")
        self._redo_order.clear()
        if not self._roi_set.background_rois:
            self._auto_add_sky_patches()
        else:
            self.canvas.set_roi_set(self._roi_set)
            self._refresh_roi_list()
        self._mark_phases_stale(("P1", "P2", "P3"))
        n_bg = len(self._roi_set.background_rois)
        self.lbl_run_status.setText(f"Seed AHD diterapkan: S1 + {n_bg} Sky Background siap dianalisis.")

    def _auto_add_sky_patches(self) -> None:
        """Menambahkan 2–4 sky background patches non-overlap di sekitar Signal ROI (menghindari tepi citra)."""
        if self._active_snapshot is None:
            return
        w, h = self._active_snapshot.width, self._active_snapshot.height
        sig_bb = (
            self._roi_set.signal_roi.bounding_box(w, h)
            if self._roi_set.signal_roi is not None
            else (w // 3, h // 3, 2 * w // 3, 2 * h // 3)
        )
        if sig_bb is None:
            return
        sx0, sy0, sx1, sy1 = sig_bb
        margin = max(12, min(w, h) // 25)
        patch_w = max(24, min(90, (sx1 - sx0) // 2))
        patch_h = max(24, min(90, (sy1 - sy0) // 2))
        gap = max(12, patch_w // 4)
        cx, cy = (sx0 + sx1) // 2, (sy0 + sy1) // 2

        candidates = [
            (sx0 - gap - patch_w, cy - patch_h // 2, patch_w, patch_h),
            (sx1 + gap, cy - patch_h // 2, patch_w, patch_h),
            (cx - patch_w // 2, sy0 - gap - patch_h, patch_w, patch_h),
            (cx - patch_w // 2, sy1 + gap, patch_w, patch_h),
        ]
        for bx, by, bw, bh in candidates:
            if bx >= margin and by >= margin and (bx + bw) <= (w - margin) and (by + bh) <= (h - margin):
                self._roi_set.add_background_roi(
                    RoiRegion(
                        region_id="",
                        kind=RoiKind.BACKGROUND,
                        shape_type=RoiShapeType.RECTANGLE,
                        rect=(float(bx), float(by), float(bw), float(bh)),
                    )
                )
        self._history_order.append("ROI")
        self._redo_order.clear()
        self.canvas.set_roi_set(self._roi_set)
        self._refresh_roi_list()
        self._mark_phases_stale(("P1", "P2", "P3"))

    # ------------------------------------------------------------------
    # Eksekusi Analisis Asinkron (Phase 1 / 2 / 3 / ALL)
    # ------------------------------------------------------------------
    def _build_configs(self) -> tuple[PhotometricConfig, Phase2Config, Phase3Config]:
        def _as_enum(raw: Any, enum_cls: Any, default: Any) -> Any:
            if isinstance(raw, enum_cls):
                return raw
            if raw is None:
                return default
            try:
                return enum_cls(str(raw))
            except ValueError:
                return default

        ch = _as_enum(self.cmb_channel.currentData(), AnalysisChannel, AnalysisChannel.LUMINANCE)

        p1_cfg = PhotometricConfig(
            channel=ch,
            background_estimator=_as_enum(self.cmb_bg_est.currentData(), BackgroundEstimator, BackgroundEstimator.MEDIAN),
            noise_estimator=_as_enum(self.cmb_noise_est.currentData(), NoiseEstimator, NoiseEstimator.MAD),
            multi_bg_mode=_as_enum(self.cmb_mbg_mode.currentData(), MultiBackgroundMode, MultiBackgroundMode.MEDIAN_OF_MEDIANS),
            sigma_clip_enabled=self.chk_sigma_clip.isChecked(),
            sigma_clip_sigma=float(self.spn_clip_sigma.value()),
        )

        cal_enabled = self.chk_cal_enable.isChecked()
        cal_unit = (
            _as_enum(self.cmb_cal_unit.currentData(), CalibrationUnit, CalibrationUnit.ARCSEC)
            if cal_enabled
            else CalibrationUnit.PIXEL
        )
        cal = PixelScaleCalibration(
            enabled=cal_enabled,
            unit=cal_unit,
            scale_x=float(self.spn_cal_x.value()) if cal_enabled else 1.0,
            scale_y=float(self.spn_cal_y.value()) if cal_enabled else 1.0,
            source_note="User calibrated scale" if cal_enabled else "Pixel space (uncalibrated)",
        )

        p2_cfg = Phase2Config(
            channel=ch,
            segmentation_method=_as_enum(self.cmb_seg_method.currentData(), SegmentationMethod, SegmentationMethod.BACKGROUND_RELATIVE),
            polarity=_as_enum(self.cmb_polarity.currentData(), SignalPolarity, SignalPolarity.BRIGHTER_THAN_BG),
            bg_k_sigma=float(self.spn_k_sigma.value()),
            cross_section_step_px=float(self.spn_cs_step.value()),
            endpoint_guard_percent=float(self.spn_guard_pct.value()),
            manual_endpoint_a=self._manual_endpoint_a,
            manual_endpoint_b=self._manual_endpoint_b,
            calibration=cal,
            run_sensitivity=True,
        )

        p3_cfg = Phase3Config(
            smoothing_mode=_as_enum(self.cmb_smoothing.currentData(), SmoothingMode, SmoothingMode.LIGHT),
            robust_loss=_as_enum(self.cmb_loss.currentData(), RobustLossType, RobustLossType.SOFT_L1),
            half_circle_tolerance_deg=float(self.spn_180_tol.value()),
            calibration=cal,
            run_sensitivity_propagation=True,
        )
        return p1_cfg, p2_cfg, p3_cfg

    def run_analysis(self, scope: str = "ALL", *, synchronous: bool = False) -> None:
        """Menjalankan analisis kuantitatif (asinkron via QThread atau sinkron untuk uji otomatis)."""
        if self._active_snapshot is None:
            return
        if scope == "PHASE3" and self._p2_result is None:
            scope = "ALL"

        p1_cfg, p2_cfg, p3_cfg = self._build_configs()
        self._request_counter += 1
        req_id = self._request_counter
        self.lbl_run_status.setText(f"Menghitung ({scope})...")
        self.btn_run_all.setEnabled(False)

        if synchronous:
            worker = QuantitativeAnalysisWorker(
                request_id=req_id,
                run_scope=scope,
                snapshot=self._active_snapshot,
                signal_roi=self._roi_set.signal_roi,
                background_rois=list(self._roi_set.background_rois),
                manual_mask=self._manual_mask,
                p1_config=p1_cfg,
                p2_config=p2_cfg,
                p3_config=p3_cfg,
                existing_p1=self._p1_result,
                existing_p2=self._p2_result,
                parent=self,
            )
            worker.finished_bundle.connect(self._on_worker_finished)
            worker.failed.connect(self._on_worker_failed)
            worker.run()
            return

        if self._worker is not None and self._worker.isRunning():
            self._worker.quit()
            self._worker.wait(500)

        self._worker = QuantitativeAnalysisWorker(
            request_id=req_id,
            run_scope=scope,
            snapshot=self._active_snapshot,
            signal_roi=self._roi_set.signal_roi,
            background_rois=list(self._roi_set.background_rois),
            manual_mask=self._manual_mask,
            p1_config=p1_cfg,
            p2_config=p2_cfg,
            p3_config=p3_cfg,
            existing_p1=self._p1_result,
            existing_p2=self._p2_result,
            parent=self,
        )
        self._worker.finished_bundle.connect(self._on_worker_finished)
        self._worker.failed.connect(self._on_worker_failed)
        self._worker.start()

    def _on_worker_failed(self, request_id: int, message: str) -> None:
        if request_id != self._request_counter:
            return
        self.btn_run_all.setEnabled(True)
        self.lbl_run_status.setText("Galat perhitungan")
        get_logger().error(LogModule.MEASUREMENT, message)
        if self.isVisible() and "PYTEST_CURRENT_TEST" not in os.environ:
            QMessageBox.warning(self, "Quantitative Hilal Analysis", message)

    def _on_worker_finished(self, bundle: QuantitativeBundle) -> None:
        if bundle.request_id != self._request_counter:
            return
        self.btn_run_all.setEnabled(True)

        if bundle.phase1 is not None:
            self._p1_result = bundle.phase1
            self._phase_states["P1"] = "VALID"
            self._render_phase1(bundle.phase1)
        if bundle.phase2 is not None:
            self._p2_result = bundle.phase2
            self._phase_states["P2"] = "VALID"
            self.canvas.set_phase2_result(bundle.phase2)
            self._render_phase2(bundle.phase2)
        if bundle.phase3 is not None:
            self._p3_result = bundle.phase3
            self._phase_states["P3"] = "VALID"
            self.canvas.set_phase3_result(bundle.phase3)
            self._render_phase3(bundle.phase3)

        self._refresh_phase_status_badges()
        self._render_audit_text()
        self._log_to_console(bundle)

    # ------------------------------------------------------------------
    # Render Hasil ke Panel GUI
    # ------------------------------------------------------------------
    def _render_phase1(self, r: PhotometricResult) -> None:
        self.lbl_p1_lsnr.setText(
            _fmt_num(r.local_snr.value, 3, " σ")
            if r.local_snr.status == MeasurementStatus.AVAILABLE
            else r.local_snr.status.value
        )
        self.lbl_p1_lsnr_sub.setText(r.local_snr.reason)

        self.lbl_p1_isnr.setText(
            _fmt_num(r.integrated_snr.value, 3, " σ")
            if r.integrated_snr.status == MeasurementStatus.AVAILABLE
            else "Not Available"
        )
        self.lbl_p1_isnr_sub.setText(r.integrated_snr.reason)

        self.lbl_p1_cnr.setText(
            _fmt_num(r.cnr.value, 3) if r.cnr.status == MeasurementStatus.AVAILABLE else r.cnr.status.value
        )
        self.lbl_p1_cnr_sub.setText(f"Net Flux: {_fmt_num(r.net_flux, 5)}")

        rel_txt = _fmt_num(r.relative_contrast.value, 3) if r.relative_contrast.value is not None else "N/A"
        web_txt = _fmt_num(r.weber_contrast.value, 3) if r.weber_contrast.value is not None else "N/A"
        self.lbl_p1_contrast.setText(f"{rel_txt} / {web_txt}")
        self.lbl_p1_contrast_sub.setText("Relative / Weber")

        rows = []
        if r.signal_stats is not None:
            rows.append(r.signal_stats)
        rows.extend(r.background_regions)
        if r.combined_background is not None:
            rows.append(r.combined_background)

        self.tbl_p1.setRowCount(len(rows))
        for i, st in enumerate(rows):
            vals = [
                st.region_id,
                str(st.used_pixels),
                _fmt_num(st.mean, 4),
                _fmt_num(st.median, 4),
                _fmt_num(st.robust_sigma_mad, 4),
                _fmt_num(st.std, 4),
                f"{st.clipped_pixels}/{st.saturated_pixels}",
            ]
            for j, v in enumerate(vals):
                self.tbl_p1.setItem(i, j, QTableWidgetItem(v))

        self.chart_hist.set_data(
            r.histogram,
            signal_mean=r.signal_level_used,
            bg_level=r.background_level_used,
        )

    def _render_phase2(self, r: Phase2Result) -> None:
        unit = r.config.calibration.unit_label
        rows: list[tuple[str, str, str]] = []
        if r.quality:
            rows.append(("Komponen / Lubang", f"{r.quality.connected_components} CC / {r.quality.hole_count} hole", f"Threshold: {_fmt_num(r.quality.threshold_used, 4)}"))
        if r.dimensions:
            d = r.dimensions
            rows.extend([
                ("Mask Area", f"{d.mask_area_px} px²", f"{d.mask_area_cal:.4g} {unit}²"),
                ("Contour Area", f"{d.contour_area_px:.2f} px²", f"{d.contour_area_cal:.4g} {unit}²"),
                ("Bounding Box (W × H)", f"{d.bbox_width_px} × {d.bbox_height_px} px", f"{d.bbox_width_cal:.3g} × {d.bbox_height_cal:.3g} {unit}"),
                ("Max Feret Diameter", _fmt_num(d.max_feret_px, 4, " px"), _fmt_num(d.max_feret_cal, 4, f" {unit}")),
                ("Min Feret Diameter", _fmt_num(d.min_feret_px, 4, " px"), _fmt_num(d.min_feret_cal, 4, f" {unit}")),
                ("Perimeter", _fmt_num(d.perimeter_px, 4, " px"), _fmt_num(d.perimeter_cal, 4, f" {unit}")),
                ("Centroid (x, y)", f"({d.centroid_xy[0]:.2f}, {d.centroid_xy[1]:.2f})" if d.centroid_xy else "Not Available", "Source coords"),
                ("Solidity / Eccentricity", f"{_fmt_num(d.solidity, 3)} / {_fmt_num(d.eccentricity, 3)}", f"Aspect: {_fmt_num(d.aspect_ratio, 3)}"),
            ])
        if r.centerline:
            c = r.centerline
            rows.extend([
                ("Centerline Length", _fmt_num(c.path_length_px, 4, " px"), _fmt_num(c.path_length_cal, 4, f" {unit}")),
                ("Endpoint Distance (Chord)", _fmt_num(c.chord_length_px, 4, " px"), _fmt_num(c.chord_length_cal, 4, f" {unit}")),
            ])
        if r.thickness:
            t = r.thickness
            rows.extend([
                ("Thickness Max (Cross-Sec)", _fmt_num(t.cross_section_full_px.max_val, 3, " px"), _fmt_num(t.cross_section_full_cal.max_val, 3, f" {unit}")),
                ("Thickness Mean (Interior)", _fmt_num(t.cross_section_interior_px.mean_val, 3, " px"), f"Median: {_fmt_num(t.cross_section_interior_px.median_val, 3, ' px')}"),
                ("Thickness EDT Max / Mean", f"{_fmt_num(t.edt_full_px.max_val, 3)} / {_fmt_num(t.edt_interior_px.mean_val, 3)} px", f"Guard: {t.endpoint_guard_percent:.0f}%"),
            ])
        if r.sensitivity:
            sens_summary = ", ".join(
                f"{v.variant_name}: ΔA={v.delta_area_pct:+.1f}%"
                for v in r.sensitivity
                if v.delta_area_pct is not None
            )
            rows.append(("Sensitivitas Segmentasi", f"{len(r.sensitivity)} varian", sens_summary))

        self.tbl_p2.setRowCount(len(rows))
        for i, (k, v1, v2) in enumerate(rows):
            self.tbl_p2.setItem(i, 0, QTableWidgetItem(k))
            self.tbl_p2.setItem(i, 1, QTableWidgetItem(v1))
            self.tbl_p2.setItem(i, 2, QTableWidgetItem(v2))

        self.chart_thickness.set_result(r.thickness)

    def _render_phase3(self, r: Phase3Result) -> None:
        ag = r.arc_geometry
        cf = r.circle_fit
        cv_res = r.curvature
        ef = r.ellipse_fit
        tg = r.tangents
        u = r.unit_label

        self.lbl_hc_class.setText(ag.half_circle_class.value)
        color_map = {
            HalfCircleClass.LESS_THAN_180: "#38BDF8",
            HalfCircleClass.APPROXIMATELY_180: "#4ADE80",
            HalfCircleClass.GREATER_THAN_180: "#F59E0B",
            HalfCircleClass.INDETERMINATE: "#F87171",
        }
        self.lbl_hc_class.setStyleSheet(f"color: {color_map.get(ag.half_circle_class, '#E2E8F0')};")
        self.lbl_hc_detail.setText(ag.half_circle_reason)

        rows: list[tuple[str, str, str]] = [
            ("Sudut Pusat (Image-Plane)", _fmt_num(ag.central_angle_deg, 4, " °"), f"Δ180°={_fmt_num(ag.delta_from_180_deg, 3, '°')} | Fraksi={_fmt_num(ag.half_circle_fraction, 3)}"),
            ("Kualitas Circle Fit", cf.fit_quality.value, f"NRMSE={_fmt_num(cf.nrmse_chord, 4)} | Loss={cf.loss_used.value} | Init={cf.init_method}"),
            ("Radius of Curvature (R)", _fmt_num(cf.radius, 4, f" {u}"), f"κ_global={_fmt_num(cf.global_curvature, 4, f' 1/{u}')}"),
            ("Radial RMSE / P95 / Max", f"{_fmt_num(cf.rmse, 3)} / {_fmt_num(cf.p95_abs_residual, 3)} / {_fmt_num(cf.max_abs_residual, 3)} {u}", "Jarak radial terhadap lingkaran fit"),
            ("Arc Length (Fit / Meas)", f"{_fmt_num(ag.arc_length_fitted, 4)} / {_fmt_num(ag.arc_length_measured, 4)} {u}", f"Q=L/c={_fmt_num(ag.ratio_q_arc_to_chord, 4)} (180°: 1.571)"),
            ("Chord (Meas / 2R sin θ/2)", f"{_fmt_num(ag.chord_measured, 4)} / {_fmt_num(ag.chord_theoretical, 4)} {u}", f"Konsistensi err={_fmt_num(ag.chord_consistency_error_pct, 3, '%')}"),
            ("Sagitta (Fit / Meas)", f"{_fmt_num(ag.sagitta_fitted, 4)} / {_fmt_num(ag.sagitta_measured, 4)} {u}", f"S=s/c={_fmt_num(ag.ratio_s_sagitta_to_chord, 4)} (180°: 0.500)"),
            ("Kelengkungan Lokal |κ|", f"Med={_fmt_num(cv_res.median_abs_kappa, 4)} | CV={_fmt_num(cv_res.curvature_cv, 3)}", f"∫κds={_fmt_num(cv_res.integrated_turning_angle_deg, 3, '°')}"),
            ("Endpoint Tangent Diff", _fmt_num(tg.tangent_direction_diff_deg, 3, " °"), f"Window: {tg.window_points_used} titik"),
            ("Circle vs Ellipse", ef.suitability.value, f"e={_fmt_num(ef.eccentricity, 3)} | Ellipse RMSE={_fmt_num(ef.rmse, 3)}"),
        ]
        if r.sensitivity_range is not None:
            sr = r.sensitivity_range
            rows.append((
                sr.label,
                f"[{_fmt_num(sr.angle_min_deg, 3)}°, {_fmt_num(sr.angle_max_deg, 3)}°]",
                f"Span={_fmt_num(sr.angle_span_deg, 3, '°')} | Straddles 180°={sr.straddles_180_deg}",
            ))

        self.tbl_p3.setRowCount(len(rows))
        for i, (k, v1, v2) in enumerate(rows):
            self.tbl_p3.setItem(i, 0, QTableWidgetItem(k))
            self.tbl_p3.setItem(i, 1, QTableWidgetItem(v1))
            self.tbl_p3.setItem(i, 2, QTableWidgetItem(v2))

        self.chart_curvature.set_result(r)

    def _render_audit_text(self) -> None:
        lines: list[str] = []
        if self._active_snapshot:
            lines.append("=== SUMBER DATA ===")
            lines.append(f"File: {self._active_snapshot.filename}")
            lines.append(f"Layer: {self._active_snapshot.source_layer.value}")
            lines.append(f"Domain: {self._active_snapshot.source_domain.value}")
            lines.append(f"Kelas Data: {self._active_snapshot.data_class.value}")
            lines.append("")

        warns: list[str] = []
        if self._p1_result:
            warns.extend(self._p1_result.warnings)
        if self._p2_result:
            warns.extend(self._p2_result.warnings)
        if self._p3_result:
            warns.extend(self._p3_result.warnings)
        lines.append("=== PERINGATAN & AUDIT KUALITAS ===")
        if warns:
            for idx, w in enumerate(dict.fromkeys(warns), 1):
                lines.append(f"{idx}. {w}")
        else:
            lines.append("Tidak ada peringatan kritis.")

        lines.append("")
        lines.append("=== DOKUMENTASI RUMUS ===")
        for k, doc in FORMULA_DOCS.items():
            lines.append(f"- {k}: {doc}")
        self.txt_audit.setPlainText("\n".join(lines))

    def _log_to_console(self, bundle: QuantitativeBundle) -> None:
        logger = get_logger()
        parts: list[str] = []
        if bundle.phase1 is not None:
            p1 = bundle.phase1
            snr_str = _fmt_num(p1.local_snr.value, 3) if p1.local_snr.value is not None else "N/A"
            cnr_str = _fmt_num(p1.cnr.value, 3) if p1.cnr.value is not None else "N/A"
            logger.success(
                LogModule.MEASUREMENT,
                f"Phase 1 Photometry ({p1.source_domain.value}, {p1.channel_used.value}): "
                f"Local SNR={snr_str}, CNR={cnr_str}, BG Regions={len(p1.background_regions)}",
                details={"duration_ms": round(p1.elapsed_ms, 2)},
            )
            parts.append(f"P1:{p1.elapsed_ms:.0f}ms")
        if bundle.phase2 is not None:
            p2 = bundle.phase2
            area = p2.dimensions.mask_area_px if p2.dimensions else 0
            clen = _fmt_num(p2.centerline.path_length_px, 3) if p2.centerline else "N/A"
            max_th = _fmt_num(p2.thickness.cross_section_full_px.max_val, 3) if p2.thickness else "N/A"
            logger.success(
                LogModule.MEASUREMENT,
                f"Phase 2 Morphometry ({p2.config.segmentation_method.value}): "
                f"Area={area} px², Length={clen} px, MaxThick={max_th} px",
                details={"duration_ms": round(p2.elapsed_ms, 2)},
            )
            parts.append(f"P2:{p2.elapsed_ms:.0f}ms")
        if bundle.phase3 is not None:
            p3 = bundle.phase3
            ang = _fmt_num(p3.arc_geometry.central_angle_deg, 3, "°")
            rad = _fmt_num(p3.circle_fit.radius, 3, f" {p3.unit_label}")
            logger.success(
                LogModule.GEOMETRY,
                f"Phase 3 Geometry: Arc={ang} ({p3.arc_geometry.half_circle_class.value}), "
                f"R={rad}, Fit={p3.circle_fit.fit_quality.value}",
                details={"duration_ms": round(p3.elapsed_ms, 2)},
            )
            parts.append(f"P3:{p3.elapsed_ms:.0f}ms")
        self.lbl_run_status.setText("Selesai (" + ", ".join(parts) + ")")

    # ------------------------------------------------------------------
    # Ekspor Hasil
    # ------------------------------------------------------------------
    def export_full_bundle_to_dir(self, out_dir: str | Path) -> list[Path]:
        """Mengekspor seluruh artefak Phase 1 + 2 + 3 yang tersedia ke folder tujuan."""
        folder = Path(out_dir)
        folder.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        base_img = self._active_snapshot.data if self._active_snapshot is not None else None

        if self._p1_result is not None:
            written.append(export_photometry_csv(self._p1_result, folder / "phase1_photometry.csv"))
            written.append(export_photometry_json(self._p1_result, folder / "phase1_photometry.json"))
            written.append(export_roi_json(self._p1_result, folder / "phase1_roi_geometry.json"))
            written.append(export_histogram_csv(self._p1_result, folder / "phase1_histogram.csv"))
        if self._p2_result is not None:
            written.append(export_morphometry_csv(self._p2_result, folder / "phase2_morphometry.csv"))
            written.append(export_morphometry_json(self._p2_result, folder / "phase2_morphometry.json"))
            written.append(export_thickness_profile_csv(self._p2_result, folder / "phase2_thickness_profile.csv"))
            written.append(export_mask_png(self._p2_result, folder / "phase2_mask.png"))
            if base_img is not None:
                written.append(export_morphometry_overlay_png(self._p2_result, base_img, folder / "phase2_overlay.png"))
        if self._p3_result is not None:
            written.append(export_geometry_csv(self._p3_result, folder / "phase3_geometry.csv"))
            written.append(export_geometry_json(self._p3_result, folder / "phase3_geometry.json"))
            written.append(export_curvature_profile_csv(self._p3_result, folder / "phase3_curvature_profile.csv"))
            written.append(export_residuals_and_angles_csv(self._p3_result, folder / "phase3_residuals_angles.csv"))
            w = self._active_snapshot.width if self._active_snapshot else 800
            h = self._active_snapshot.height if self._active_snapshot else 600
            written.append(export_geometry_svg(self._p3_result, folder / "phase3_geometry.svg", width=w, height=h))
            if base_img is not None:
                written.append(export_geometry_overlay_png(self._p3_result, base_img, folder / "phase3_overlay.png"))

        if written:
            get_logger().success(
                LogModule.EXPORT,
                f"Ekspor paket Quantitative Hilal Analysis: {len(written)} berkas disimpan ke {folder}",
            )
        return written

    def export_full_bundle_dialog(self) -> None:
        from hilalone.core.storage import get_source_directory_manager

        default_dir = str(get_source_directory_manager().get_default_output_directory())
        folder = QFileDialog.getExistingDirectory(
            self,
            "Pilih Folder Tujuan Ekspor Quantitative Hilal Analysis",
            default_dir,
        )
        if not folder:
            return
        written = self.export_full_bundle_to_dir(folder)
        QMessageBox.information(
            self,
            "Ekspor Selesai",
            f"Berhasil mengekspor {len(written)} berkas analisis kuantitatif ke:\n{folder}",
        )

    def _export_single(self, kind: str) -> None:
        if kind.startswith("p1") and self._p1_result is None:
            QMessageBox.information(self, "Ekspor", "Jalankan Phase 1 terlebih dahulu.")
            return
        if kind.startswith("p2") and self._p2_result is None:
            QMessageBox.information(self, "Ekspor", "Jalankan Phase 2 terlebih dahulu.")
            return
        if kind.startswith("p3") and self._p3_result is None:
            QMessageBox.information(self, "Ekspor", "Jalankan Phase 3 terlebih dahulu.")
            return

        from hilalone.core.storage import get_source_directory_manager

        ext_map = {
            "p1_csv": ("phase1_photometry", "csv", "CSV (*.csv)"),
            "p1_json": ("phase1_photometry", "json", "JSON (*.json)"),
            "p2_csv": ("phase2_morphometry", "csv", "CSV (*.csv)"),
            "p2_mask": ("phase2_mask", "png", "PNG (*.png)"),
            "p3_csv": ("phase3_geometry", "csv", "CSV (*.csv)"),
            "p3_svg": ("phase3_geometry", "svg", "SVG (*.svg)"),
        }
        output_type, ext, flt = ext_map[kind]
        default_path = get_source_directory_manager().get_export_path(output_type, ext)
        path, _ = QFileDialog.getSaveFileName(self, "Simpan Hasil Analisis", str(default_path), flt)
        if not path:
            return
        if kind == "p1_csv" and self._p1_result:
            export_photometry_csv(self._p1_result, path)
        elif kind == "p1_json" and self._p1_result:
            export_photometry_json(self._p1_result, path)
        elif kind == "p2_csv" and self._p2_result:
            export_morphometry_csv(self._p2_result, path)
        elif kind == "p2_mask" and self._p2_result:
            export_mask_png(self._p2_result, path)
        elif kind == "p3_csv" and self._p3_result:
            export_geometry_csv(self._p3_result, path)
        elif kind == "p3_svg" and self._p3_result:
            w = self._active_snapshot.width if self._active_snapshot else 800
            h = self._active_snapshot.height if self._active_snapshot else 600
            export_geometry_svg(self._p3_result, path, width=w, height=h)
        get_logger().success(LogModule.EXPORT, f"Berkas kuantitatif disimpan: {path}")

    def closeEvent(self, event: Any) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.quit()
            self._worker.wait(1000)
        super().closeEvent(event)
