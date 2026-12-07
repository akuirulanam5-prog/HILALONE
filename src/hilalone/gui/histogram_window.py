"""Jendela Histogram Khusus & Analisis Statistik Citra Ilmiah HILALONE.

Menyediakan visualisasi distribusi intensitas piksel ilmiah secara interaktif:
  - Sumbu X: Intensitas / Nilai Piksel Ilmiah
  - Sumbu Y: Frekuensi / Jumlah Piksel
  - Skala: Linear & Logarithmic (penanganan aman log10(1 + count))
  - Mode: Grayscale, Red, Green, Blue, RGB Overlay, Filled vs Line
  - Bins: 256, 512, 1024, Custom
  - Range: Full, Automatic, Custom Min/Max
  - Interaksi: Hover crosshair & values, Zoom, Pan, Reset
  - Statistik Lengkap: Min, Max, Mean, Median, StdDev, Total, Zero, Saturated, Percentile
  - Ekspor: Grafik ke PNG & Tabel Data ke CSV
"""

from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Any

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from hilalone.gui.icons import create_themed_vector_icon, create_vector_icon
from hilalone.gui.theme.main_processing_tokens import get_theme_tokens


class HistogramCanvas(QWidget):
    """Widget kanvas grafik histogram interaktif berkinerja tinggi berbasis QPainter."""

    hover_info_changed = Signal(str)  # Informasi teks saat mouse hover di atas kurva

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(420, 260)

        # Data model
        self._data: np.ndarray | None = None
        self._bins: int = 256
        self._is_log_scale: bool = False
        self._is_filled: bool = True
        self._channel_mode: str = "AUTO"  # "AUTO", "RGB_OVERLAY", "RED", "GREEN", "BLUE", "GRAY"
        self._custom_range: tuple[float, float] | None = None

        # Histogram cache per kanal: tuple of (counts, bin_edges, bin_centers, max_count)
        self._hist_cache: dict[int, tuple[np.ndarray, np.ndarray, np.ndarray, float]] = {}

        # Navigasi & interaksi (Zoom & Pan pada X)
        self._zoom_factor: float = 1.0
        self._pan_offset_x: float = 0.0
        self._last_mouse_pos: QPointF | None = None
        self._hover_x: float | None = None
        self._hover_y: float | None = None
        self._is_night_vision: bool = False

    def set_data(
        self,
        arr: np.ndarray | None,
        bins: int = 256,
        is_log: bool = False,
        is_filled: bool = True,
        channel_mode: str = "AUTO",
        custom_range: tuple[float, float] | None = None,
    ) -> None:
        """Memperbarui data dan menghitung ulang bin histogram."""
        self._data = arr
        self._bins = max(16, int(bins))
        self._is_log_scale = is_log
        self._is_filled = is_filled
        self._channel_mode = channel_mode
        self._custom_range = custom_range
        self._recompute_histogram()
        self.update()

    def reset_view(self) -> None:
        self._zoom_factor = 1.0
        self._pan_offset_x = 0.0
        self.update()

    def _recompute_histogram(self) -> None:
        self._hist_cache.clear()
        if self._data is None or self._data.size == 0:
            return

        work = np.asarray(self._data, dtype=np.float64)
        finite_mask = np.isfinite(work)
        if not np.any(finite_mask):
            return

        is_rgb = (work.ndim == 3 and work.shape[2] >= 3)

        # Rentang hitung (untuk RGBA gunakan 3 kanal warna RGB saja agar alpha tidak mendistorsi)
        rgb_work = work[..., :3] if is_rgb else work
        rgb_finite = np.isfinite(rgb_work)
        if not np.any(rgb_finite):
            return

        if self._custom_range is not None:
            r_min, r_max = self._custom_range
        else:
            r_min = float(np.min(rgb_work[rgb_finite]))
            r_max = float(np.max(rgb_work[rgb_finite]))

        if math.isclose(r_min, r_max, abs_tol=1e-7):
            r_max = r_min + 1.0

        hist_range = (r_min, r_max)

        if is_rgb:
            for c in (0, 1, 2):
                plane = rgb_work[..., c]
                plane_finite = plane[np.isfinite(plane)]
                if plane_finite.size == 0:
                    continue
                counts, edges = np.histogram(plane_finite, bins=self._bins, range=hist_range)
                centers = 0.5 * (edges[:-1] + edges[1:])
                max_c = float(np.max(counts)) if counts.size > 0 else 1.0
                self._hist_cache[c] = (counts, edges, centers, max_c)

            # Indeks 3: Rata-rata gabungan RGB (kurva netral)
            mean_plane = np.mean(rgb_work, axis=2)
            mean_finite = mean_plane[np.isfinite(mean_plane)]
            if mean_finite.size > 0:
                counts, edges = np.histogram(mean_finite, bins=self._bins, range=hist_range)
                centers = 0.5 * (edges[:-1] + edges[1:])
                max_c = float(np.max(counts)) if counts.size > 0 else 1.0
                self._hist_cache[3] = (counts, edges, centers, max_c)
        else:
            plane_finite = rgb_work[rgb_finite]
            counts, edges = np.histogram(plane_finite, bins=self._bins, range=hist_range)
            centers = 0.5 * (edges[:-1] + edges[1:])
            max_c = float(np.max(counts)) if counts.size > 0 else 1.0
            self._hist_cache[0] = (counts, edges, centers, max_c)

    def paintEvent(self, event: Any) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w, h = self.width(), self.height()
        is_nv = bool(self._is_night_vision)
        tokens = get_theme_tokens(is_nv)

        # Latar belakang kanvas grafik
        bg_rect = QRectF(0, 0, w, h)
        painter.fillRect(bg_rect, QColor(tokens.bg_canvas))

        # Margin area plot (lebih hemat ruang untuk panel dock)
        margin_left = 56
        margin_bottom = 28
        margin_top = 14
        margin_right = 16

        plot_w = max(10, w - margin_left - margin_right)
        plot_h = max(10, h - margin_top - margin_bottom)
        plot_rect = QRectF(margin_left, margin_top, plot_w, plot_h)

        # Gambar bingkai dan garis grid
        painter.setPen(QPen(QColor(tokens.border_subtle), 1))
        painter.setBrush(QColor(tokens.bg_panel))
        painter.drawRect(plot_rect)

        grid_pen = QPen(QColor(tokens.chart_grid), 1, Qt.PenStyle.DashLine)
        painter.setPen(grid_pen)
        for gy in range(1, 5):
            yy = margin_top + (plot_h * gy / 5)
            painter.drawLine(QPointF(margin_left, yy), QPointF(margin_left + plot_w, yy))
        for gx in range(1, 5):
            xx = margin_left + (plot_w * gx / 5)
            painter.drawLine(QPointF(xx, margin_top), QPointF(xx, margin_top + plot_h))

        if not self._hist_cache:
            painter.setPen(QColor(tokens.text_muted))
            painter.drawText(plot_rect, Qt.AlignmentFlag.AlignCenter, "Tidak ada data citra")
            return

        # Cari nilai maksimum Y
        max_y_global = 1.0
        for c_idx, (counts, edges, centers, max_c) in self._hist_cache.items():
            if self._is_log_scale:
                val = math.log10(1.0 + max_c)
            else:
                val = max_c
            if val > max_y_global:
                max_y_global = val

        if max_y_global <= 0.0:
            max_y_global = 1.0

        # Label Sumbu Y
        painter.setPen(QColor(tokens.text_muted))
        font = QFont("Segoe UI", 8)
        painter.setFont(font)
        y_label_top = f"{int(10**max_y_global - 1):,}" if self._is_log_scale else f"{int(max_y_global):,}"
        painter.drawText(QRectF(2, margin_top - 6, margin_left - 8, 16), Qt.AlignmentFlag.AlignRight, y_label_top)
        painter.drawText(QRectF(2, margin_top + plot_h - 10, margin_left - 8, 16), Qt.AlignmentFlag.AlignRight, "0")

        # Label Sumbu X (Min dan Max rentang)
        sample_edges = next(iter(self._hist_cache.values()))[1]
        x_min_val, x_max_val = float(sample_edges[0]), float(sample_edges[-1])
        painter.drawText(
            QRectF(margin_left, margin_top + plot_h + 4, 80, 16),
            Qt.AlignmentFlag.AlignLeft,
            f"{x_min_val:.2f}",
        )
        painter.drawText(
            QRectF(margin_left + plot_w - 80, margin_top + plot_h + 4, 80, 16),
            Qt.AlignmentFlag.AlignRight,
            f"{x_max_val:.2f}",
        )
        # Judul Sumbu
        scale_tag = "Log(Piksel + 1)" if self._is_log_scale else "Jumlah Piksel"
        painter.drawText(
            QRectF(margin_left + (plot_w / 2) - 100, margin_top + plot_h + 4, 200, 16),
            Qt.AlignmentFlag.AlignCenter,
            f"Intensitas — [{scale_tag}]",
        )

        # Warna kanal:
        # - Standard Dark: Merah, Hijau, Biru cerah + Rata-rata Netral (abu-putih)
        # - Night Vision Red: Merah gelap, Hijau gelap redup, Biru gelap redup + Rata-rata Netral merah-redup
        if is_nv:
            colors = {
                0: (QColor(220, 38, 38, 225), QColor(185, 28, 28, 55), Qt.PenStyle.SolidLine),      # Dark Red
                1: (QColor(21, 128, 61, 215), QColor(22, 101, 52, 50), Qt.PenStyle.SolidLine),      # Dark Green
                2: (QColor(29, 78, 216, 215), QColor(30, 58, 138, 50), Qt.PenStyle.SolidLine),      # Dark Blue
                3: (QColor(214, 158, 158, 210), QColor(180, 120, 120, 35), Qt.PenStyle.SolidLine),  # Neutral Avg (NV)
            }
            mono_color = (QColor(tokens.chart_primary), QColor(239, 68, 68, 65), Qt.PenStyle.SolidLine)
        else:
            colors = {
                0: (QColor(239, 68, 68, 200), QColor(239, 68, 68, 55), Qt.PenStyle.SolidLine),      # Red
                1: (QColor(34, 197, 94, 200), QColor(34, 197, 94, 55), Qt.PenStyle.SolidLine),      # Green
                2: (QColor(59, 130, 246, 200), QColor(59, 130, 246, 55), Qt.PenStyle.SolidLine),    # Blue
                3: (QColor(226, 232, 240, 225), QColor(203, 213, 225, 42), Qt.PenStyle.SolidLine),  # Neutral Avg
            }
            mono_color = (QColor(tokens.chart_primary), QColor(56, 189, 248, 65), Qt.PenStyle.SolidLine)

        # Tentukan kanal mana yang dirender
        is_rgb = (0 in self._hist_cache and 1 in self._hist_cache and 2 in self._hist_cache)
        channels_to_draw = []
        if is_rgb:
            if self._channel_mode in ("AUTO", "RGB_MEAN"):
                channels_to_draw = [0, 1, 2, 3]
            elif self._channel_mode == "RGB_OVERLAY":
                channels_to_draw = [0, 1, 2]
            elif self._channel_mode == "RED":
                channels_to_draw = [0]
            elif self._channel_mode == "GREEN":
                channels_to_draw = [1]
            elif self._channel_mode == "BLUE":
                channels_to_draw = [2]
            elif self._channel_mode == "GRAY":
                channels_to_draw = [3]
            else:
                channels_to_draw = [0, 1, 2, 3]
        else:
            channels_to_draw = [0]

        # Gambar kurva setiap kanal
        for c_idx in channels_to_draw:
            if c_idx not in self._hist_cache:
                continue
            counts, edges, centers, _ = self._hist_cache[c_idx]
            nb = len(counts)
            if nb == 0:
                continue

            pen_col, brush_col, pen_style = colors.get(c_idx, mono_color) if is_rgb else mono_color

            path = QPainterPath()
            path.moveTo(margin_left, margin_top + plot_h)

            for b_idx in range(nb):
                cnt = float(counts[b_idx])
                val_y = math.log10(1.0 + cnt) if self._is_log_scale else cnt
                y_norm = np.clip(val_y / max_y_global, 0.0, 1.0)

                px = margin_left + (b_idx / (nb - 1 if nb > 1 else 1)) * plot_w
                py = margin_top + plot_h - (y_norm * plot_h)
                path.lineTo(px, py)

            if self._is_filled:
                path.lineTo(margin_left + plot_w, margin_top + plot_h)
                path.closeSubpath()
                painter.setBrush(QBrush(brush_col))
            else:
                painter.setBrush(Qt.BrushStyle.NoBrush)

            painter.setPen(QPen(pen_col, 1.5, pen_style))
            painter.drawPath(path)

        # Crosshair & hover reading
        if self._hover_x is not None and plot_rect.contains(self._hover_x, self._hover_y or 0):
            crosshair_col = QColor(248, 113, 113, 140) if is_nv else QColor(255, 255, 255, 120)
            painter.setPen(QPen(crosshair_col, 1, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(self._hover_x, margin_top), QPointF(self._hover_x, margin_top + plot_h))

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        self._hover_x = pos.x()
        self._hover_y = pos.y()
        self.update()

        # Hitung estimasi nilai piksel & count di bawah kursor
        w, h = self.width(), self.height()
        margin_left, margin_top = 56, 14
        plot_w = max(10, w - margin_left - 16)

        if self._hist_cache and (margin_left <= pos.x() <= margin_left + plot_w):
            frac = (pos.x() - margin_left) / plot_w
            sample_edges = next(iter(self._hist_cache.values()))[1]
            x_min_val, x_max_val = float(sample_edges[0]), float(sample_edges[-1])
            curr_val = x_min_val + frac * (x_max_val - x_min_val)

            counts_info = []
            c_names = {0: "R", 1: "G", 2: "B", 3: "Avg"}
            is_rgb_cache = (0 in self._hist_cache and 1 in self._hist_cache and 2 in self._hist_cache)
            for c_idx, (counts, edges, centers, _) in self._hist_cache.items():
                bin_idx = int(np.clip(frac * len(counts), 0, len(counts) - 1))
                c_cnt = int(counts[bin_idx])
                c_name = c_names.get(c_idx, "Pixel") if is_rgb_cache else "Pixel"
                counts_info.append(f"{c_name}:{c_cnt:,}")

            readout = f"Intensitas: {curr_val:.4f} | Jumlah: {', '.join(counts_info)}"
            self.hover_info_changed.emit(readout)
        else:
            self.hover_info_changed.emit("")

    def leaveEvent(self, event: Any) -> None:
        self._hover_x = None
        self._hover_y = None
        self.hover_info_changed.emit("")
        self.update()


class HistogramWindow(QDialog):
    """Panel/jendela analisis histogram terpadu & ringkas untuk HILALONE."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("HILALONE — Histogram & Statistik")
        self.resize(780, 480)
        self.setMinimumSize(560, 340)

        self._raw_data: np.ndarray | None = None
        self._is_night_vision: bool = bool(getattr(parent, "_is_night_vision", False)) if parent is not None else False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(6)

        # Toolbar atas kontrol histogram (ringkas satu baris)
        top_bar = QHBoxLayout()
        top_bar.setSpacing(6)

        # Skala
        top_bar.addWidget(QLabel("Skala:"))
        self.scale_combo = QComboBox()
        self.scale_combo.addItem("Linear", False)
        self.scale_combo.addItem("Log", True)
        self.scale_combo.setMinimumHeight(26)
        self.scale_combo.currentIndexChanged.connect(self._refresh_canvas)
        top_bar.addWidget(self.scale_combo)

        # Bins
        top_bar.addWidget(QLabel("Bins:"))
        self.bins_combo = QComboBox()
        self.bins_combo.addItem("256", 256)
        self.bins_combo.addItem("512", 512)
        self.bins_combo.addItem("1024", 1024)
        self.bins_combo.addItem("Custom...", -1)
        self.bins_combo.setMinimumHeight(26)
        self.bins_combo.currentIndexChanged.connect(self._on_bins_changed)
        top_bar.addWidget(self.bins_combo)

        # Mode Tampilan Kanal
        top_bar.addWidget(QLabel("Kanal:"))
        self.channel_combo = QComboBox()
        self.channel_combo.addItem("RGB + Rata-rata", "RGB_MEAN")
        self.channel_combo.addItem("RGB (R, G, B)", "RGB_OVERLAY")
        self.channel_combo.addItem("Rata-rata (Netral)", "GRAY")
        self.channel_combo.addItem("Red", "RED")
        self.channel_combo.addItem("Green", "GREEN")
        self.channel_combo.addItem("Blue", "BLUE")
        self.channel_combo.setMinimumHeight(26)
        self.channel_combo.currentIndexChanged.connect(self._refresh_canvas)
        top_bar.addWidget(self.channel_combo)

        # Filled vs Line
        top_bar.addWidget(QLabel("Gaya:"))
        self.style_combo = QComboBox()
        self.style_combo.addItem("Filled", True)
        self.style_combo.addItem("Line", False)
        self.style_combo.setMinimumHeight(26)
        self.style_combo.currentIndexChanged.connect(self._refresh_canvas)
        top_bar.addWidget(self.style_combo)

        top_bar.addStretch(1)

        # Tombol Reset View ringkas
        self.reset_btn = QPushButton("Reset")
        self.reset_btn.setObjectName("secondaryButton")
        self.reset_btn.setToolTip("Kembalikan skala, bin, kanal, dan gaya histogram ke bawaan")
        self.reset_btn.setMinimumHeight(26)
        self.reset_btn.clicked.connect(self._on_reset_view)
        top_bar.addWidget(self.reset_btn)

        layout.addLayout(top_bar)

        # Splitter antara Kanvas Grafik (72%) dan Panel Statistik (28%)
        self._splitter = QSplitter(Qt.Orientation.Horizontal)
        self._splitter.setHandleWidth(2)
        splitter = self._splitter

        # Kanvas Grafik
        canvas_container = QWidget()
        canv_layout = QVBoxLayout(canvas_container)
        canv_layout.setContentsMargins(0, 0, 0, 0)
        canv_layout.setSpacing(2)

        self.canvas = HistogramCanvas(self)
        self.canvas.hover_info_changed.connect(self._on_hover_info_changed)
        canv_layout.addWidget(self.canvas, 1)

        self.hover_readout_lbl = QLabel("Arahkan kursor pada grafik untuk membaca nilai piksel.")
        self.hover_readout_lbl.setObjectName("infoKey")
        canv_layout.addWidget(self.hover_readout_lbl)

        splitter.addWidget(canvas_container)

        # Panel Statistik di Kanan (ringkas & tabular monospaced)
        stats_widget = QWidget()
        stats_widget.setMinimumWidth(205)
        stats_layout = QVBoxLayout(stats_widget)
        stats_layout.setContentsMargins(8, 0, 0, 0)
        stats_layout.setSpacing(4)

        stats_title = QLabel("STATISTIK")
        stats_title.setObjectName("sectionHeader")
        stats_layout.addWidget(stats_title)

        self.stats_grid = QGridLayout()
        self.stats_grid.setHorizontalSpacing(8)
        self.stats_grid.setVerticalSpacing(2)
        self._stats_labels: dict[str, QLabel] = {}

        stats_rows = [
            ("min", "Min:"),
            ("max", "Max:"),
            ("mean", "Mean:"),
            ("median", "Median:"),
            ("std", "Std Dev:"),
            ("total", "Pixels:"),
            ("zero", "Zero px:"),
            ("sat", "Saturated:"),
            ("p1", "P1%:"),
            ("p99", "P99%:"),
        ]
        for row, (k, title) in enumerate(stats_rows):
            k_lbl = QLabel(title)
            k_lbl.setObjectName("infoKey")
            v_lbl = QLabel("-")
            v_lbl.setObjectName("infoValue")
            v_lbl.setStyleSheet("font-family: 'Consolas', 'Courier New', monospace; font-size: 8.5pt;")
            v_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.stats_grid.addWidget(k_lbl, row, 0)
            self.stats_grid.addWidget(v_lbl, row, 1)
            self._stats_labels[k] = v_lbl

        stats_layout.addLayout(self.stats_grid)
        stats_layout.addStretch(1)

        # Tombol Ekspor ringkas dalam 1 baris
        export_row = QHBoxLayout()
        export_row.setSpacing(6)

        self.export_graph_btn = QPushButton("PNG")
        self.export_graph_btn.setObjectName("secondaryButton")
        self.export_graph_btn.setToolTip("Ekspor grafik histogram ke berkas PNG")
        self.export_graph_btn.setMinimumHeight(26)
        self.export_graph_btn.clicked.connect(self._export_graph_png)
        export_row.addWidget(self.export_graph_btn)

        self.export_data_btn = QPushButton("CSV")
        self.export_data_btn.setObjectName("secondaryButton")
        self.export_data_btn.setToolTip("Ekspor data tabel histogram ke berkas CSV")
        self.export_data_btn.setMinimumHeight(26)
        self.export_data_btn.clicked.connect(self._export_data_csv)
        export_row.addWidget(self.export_data_btn)

        stats_layout.addLayout(export_row)

        splitter.addWidget(stats_widget)
        splitter.setStretchFactor(0, 72)
        splitter.setStretchFactor(1, 28)
        layout.addWidget(splitter, 1)

        self.set_night_vision(self._is_night_vision)

    def set_night_vision(self, is_night_vision: bool) -> None:
        """Menyelaraskan seluruh warna kanvas, readout, dan ikon dengan mode tema aktif."""
        self._is_night_vision = bool(is_night_vision)
        self.canvas._is_night_vision = self._is_night_vision
        tokens = get_theme_tokens(self._is_night_vision)
        self._splitter.setStyleSheet(f"QSplitter::handle {{ background-color: {tokens.border_subtle}; }}")
        self.hover_readout_lbl.setStyleSheet(
            f"font-family: 'Consolas', 'Courier New', monospace; font-size: 8.5pt; color: {tokens.accent};"
        )
        self.export_graph_btn.setIcon(
            create_themed_vector_icon("camera", night_vision=self._is_night_vision, size=14)
        )
        self.export_graph_btn.setIconSize(QSize(14, 14))
        self.export_data_btn.setIcon(
            create_themed_vector_icon("download", night_vision=self._is_night_vision, size=14)
        )
        self.export_data_btn.setIconSize(QSize(14, 14))
        self.reset_btn.setIcon(
            create_themed_vector_icon("refresh-cw", night_vision=self._is_night_vision, size=13)
        )
        self.reset_btn.setIconSize(QSize(13, 13))
        self.canvas.update()

    def set_image_data(self, scientific_data: np.ndarray | None, title: str = "") -> None:
        """Memuat data array ilmiah citra asli dan memperbarui grafik & statistik."""
        self._raw_data = scientific_data
        if title:
            self.setWindowTitle(f"Histogram & Analisis Statistik Citra — {title}")
        else:
            self.setWindowTitle("Histogram & Analisis Statistik Citra")
        self._refresh_canvas()
        self._compute_statistics()

    def _on_bins_changed(self) -> None:
        val = self.bins_combo.currentData()
        if val == -1:
            custom_b, ok = QInputDialog.getInt(
                self, "Custom Bins", "Masukkan jumlah bins (16 - 4096):", value=256, minValue=16, maxValue=4096
            )
            if ok:
                self.bins_combo.setItemText(3, f"Custom ({custom_b})")
                self.bins_combo.setItemData(3, custom_b)
            else:
                self.bins_combo.setCurrentIndex(0)
        self._refresh_canvas()

    def _refresh_canvas(self) -> None:
        if self._raw_data is None:
            self.canvas.set_data(None)
            return

        bins = int(self.bins_combo.currentData())
        is_log = bool(self.scale_combo.currentData())
        is_filled = bool(self.style_combo.currentData())
        mode = str(self.channel_combo.currentData())

        self.canvas.set_data(
            self._raw_data,
            bins=bins,
            is_log=is_log,
            is_filled=is_filled,
            channel_mode=mode,
        )

    def _compute_statistics(self) -> None:
        if self._raw_data is None or self._raw_data.size == 0:
            for lbl in self._stats_labels.values():
                lbl.setText("-")
            return

        work = np.asarray(self._raw_data, dtype=np.float64)
        finite_mask = np.isfinite(work)
        finite_vals = work[finite_mask]

        if finite_vals.size == 0:
            for lbl in self._stats_labels.values():
                lbl.setText("NaN / Non-finite")
            return

        total_px = int(work.size)
        min_v = float(np.min(finite_vals))
        max_v = float(np.max(finite_vals))
        mean_v = float(np.mean(finite_vals))
        med_v = float(np.median(finite_vals))
        std_v = float(np.std(finite_vals))
        zero_px = int(np.count_nonzero(finite_vals <= 1e-6))

        # Saturasi
        if np.issubdtype(self._raw_data.dtype, np.integer):
            sat_ceiling = float(np.iinfo(self._raw_data.dtype).max)
        else:
            sat_ceiling = 1.0 if max_v <= 1.0 else max_v
        sat_px = int(np.count_nonzero(finite_vals >= sat_ceiling))

        p1_v = float(np.percentile(finite_vals, 1))
        p99_v = float(np.percentile(finite_vals, 99))

        self._stats_labels["min"].setText(f"{min_v:.4f}")
        self._stats_labels["max"].setText(f"{max_v:.4f}")
        self._stats_labels["mean"].setText(f"{mean_v:.4f}")
        self._stats_labels["median"].setText(f"{med_v:.4f}")
        self._stats_labels["std"].setText(f"{std_v:.4f}")
        self._stats_labels["total"].setText(f"{total_px:,}")
        self._stats_labels["zero"].setText(f"{zero_px:,} ({(zero_px/total_px)*100:.1f}%)")
        self._stats_labels["sat"].setText(f"{sat_px:,} ({(sat_px/total_px)*100:.1f}%)")
        self._stats_labels["p1"].setText(f"{p1_v:.4f}")
        self._stats_labels["p99"].setText(f"{p99_v:.4f}")

    def _on_hover_info_changed(self, text: str) -> None:
        if text:
            self.hover_readout_lbl.setText(text)
        else:
            self.hover_readout_lbl.setText("Arahkan mouse di atas grafik untuk melihat nilai piksel...")

    def _on_reset_view(self) -> None:
        """Mengembalikan seluruh pengaturan histogram (skala, bins, kanal, gaya) ke nilai bawaan."""
        self.scale_combo.blockSignals(True)
        self.bins_combo.blockSignals(True)
        self.channel_combo.blockSignals(True)
        self.style_combo.blockSignals(True)
        try:
            self.scale_combo.setCurrentIndex(0)
            self.bins_combo.setCurrentIndex(0)
            self.channel_combo.setCurrentIndex(0)
            self.style_combo.setCurrentIndex(0)
        finally:
            self.scale_combo.blockSignals(False)
            self.bins_combo.blockSignals(False)
            self.channel_combo.blockSignals(False)
            self.style_combo.blockSignals(False)

        self.canvas._bins = 256
        self.canvas.reset_view()
        self._refresh_canvas()
        self._compute_statistics()
        self.hover_readout_lbl.setText("Tampilan histogram direset (Linear, 256 bins, RGB, Filled).")

    def export_chart_png(self, target_path: Path | str) -> bool:
        """Mengekspor kanvas grafik histogram ke berkas gambar PNG."""
        path = Path(target_path)
        pixmap = self.canvas.grab()
        return bool(pixmap.save(str(path), "PNG"))

    def export_table_csv(self, target_path: Path | str) -> bool:
        """Mengekspor tabel data frekuensi bin histogram ke berkas CSV."""
        if not self.canvas._hist_cache:
            return False
        path = Path(target_path)
        try:
            import io
            from hilalone.core.storage import atomic_write_text

            buf = io.StringIO()
            writer = csv.writer(buf)
            headers = ["Bin_Index", "Bin_Left_Edge", "Bin_Center", "Bin_Right_Edge"]
            channels = sorted(self.canvas._hist_cache.keys())
            for c in channels:
                c_name = ["Red", "Green", "Blue"][c] if len(channels) > 1 else "Pixel_Count"
                headers.append(f"Count_{c_name}")
            writer.writerow(headers)

            nb = len(next(iter(self.canvas._hist_cache.values()))[0])
            sample_edges = next(iter(self.canvas._hist_cache.values()))[1]
            sample_centers = next(iter(self.canvas._hist_cache.values()))[2]

            for i in range(nb):
                row = [i, f"{sample_edges[i]:.6f}", f"{sample_centers[i]:.6f}", f"{sample_edges[i+1]:.6f}"]
                for c in channels:
                    row.append(int(self.canvas._hist_cache[c][0][i]))
                writer.writerow(row)
            atomic_write_text(path, buf.getvalue(), allow_overwrite=True)
            return True
        except Exception:
            return False

    def _export_graph_png(self) -> None:
        from hilalone.core.storage import get_source_directory_manager

        default_path = get_source_directory_manager().get_export_path("histogram", "png")
        path, _ = QFileDialog.getSaveFileName(
            self, "Ekspor Grafik Histogram", str(default_path), "PNG Image (*.png)"
        )
        if not path:
            return
        if self.export_chart_png(path):
            QMessageBox.information(self, "Ekspor Sukses", f"Grafik disimpan ke:\n{path}")
        else:
            QMessageBox.critical(self, "Gagal", "Gagal menyimpan gambar grafik.")

    def _export_data_csv(self) -> None:
        if not self.canvas._hist_cache:
            QMessageBox.warning(self, "Data Kosong", "Tidak ada data histogram untuk diekspor.")
            return

        from hilalone.core.storage import get_source_directory_manager

        default_path = get_source_directory_manager().get_export_path("histogram_data", "csv")
        path, _ = QFileDialog.getSaveFileName(
            self, "Ekspor Data Histogram", str(default_path), "CSV File (*.csv)"
        )
        if not path:
            return

        if self.export_table_csv(path):
            QMessageBox.information(self, "Ekspor Sukses", f"Data histogram berhasil diekspor ke:\n{path}")
        else:
            QMessageBox.critical(self, "Gagal Ekspor", "Terjadi kesalahan saat mengekspor data ke CSV.")
