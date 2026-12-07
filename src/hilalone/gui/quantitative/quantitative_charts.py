"""Widget grafik ilmiah interaktif berbasis QPainter untuk Phase 1, Phase 2, dan Phase 3.

Standar visualisasi:
  * Judul, label sumbu X & Y dengan satuan eksplisit, dan grid halus.
  * Dual encoding (garis solid vs putus-putus) agar tetap terbaca pada Night Vision Red.
  * Hover crosshair + pembacaan nilai presisi (tooltip inline) tanpa flicker.
  * Empty state informatif dan performa ringan CPU-only.
"""

from __future__ import annotations

import math
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from hilalone.quantitative.phase1.models import HistogramBinData
from hilalone.quantitative.phase2.models import ThicknessResult
from hilalone.quantitative.phase3.models import Phase3Result


def _chart_palette(night_vision: bool) -> dict[str, QColor]:
    if night_vision:
        return {
            "bg": QColor("#160709"),
            "border": QColor("#4D1E23"),
            "grid": QColor("#2E1014"),
            "text": QColor("#F0C4C4"),
            "muted": QColor("#B88484"),
            "tooltip_bg": QColor(36, 12, 16, 235),
            "tooltip_border": QColor("#8F323B"),
            "signal": QColor("#FF6B6B"),
            "bg_series": QColor("#D99B66"),
            "primary": QColor("#FF7B7B"),
            "secondary": QColor("#C99292"),
            "accent": QColor("#FDBA74"),
        }
    return {
        "bg": QColor("#0D1526"),
        "border": QColor("#1E3150"),
        "grid": QColor("#16243D"),
        "text": QColor("#E2E8F0"),
        "muted": QColor("#94A3B8"),
        "tooltip_bg": QColor(15, 25, 45, 235),
        "tooltip_border": QColor("#38BDF8"),
        "signal": QColor("#22C55E"),
        "bg_series": QColor("#38BDF8"),
        "primary": QColor("#38BDF8"),
        "secondary": QColor("#94A3B8"),
        "accent": QColor("#FB923C"),
    }


def _draw_hover_box(p: QPainter, anchor: QPointF, bounds: QRectF, lines: list[str], pal: dict[str, QColor]) -> None:
    if not lines:
        return
    font = QFont("Consolas", 8)
    p.setFont(font)
    fm = p.fontMetrics()
    w = max(fm.horizontalAdvance(line) for line in lines) + 12
    h = len(lines) * (fm.height() + 2) + 8
    x = anchor.x() + 10
    y = anchor.y() - h - 8
    if x + w > bounds.right():
        x = anchor.x() - w - 10
    if x < bounds.left():
        x = bounds.left() + 4
    if y < bounds.top():
        y = anchor.y() + 10
    if y + h > bounds.bottom():
        y = bounds.bottom() - h - 2

    box = QRectF(x, y, w, h)
    p.setBrush(pal["tooltip_bg"])
    p.setPen(QPen(pal["tooltip_border"], 1.0))
    p.drawRoundedRect(box, 4, 4)
    p.setPen(pal["text"])
    cy = y + 4 + fm.ascent()
    for line in lines:
        p.drawText(QPointF(x + 6, cy), line)
        cy += fm.height() + 2


class PhotometricHistogramChart(QWidget):
    """Histogram perbandingan distribusi intensitas Signal ROI vs Background ROI dengan hover readout."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(170)
        self.setMouseTracking(True)
        self.setAccessibleName("Histogram Fotometri Signal vs Background")
        self._data: HistogramBinData | None = None
        self._sig_mean: float | None = None
        self._bg_level: float | None = None
        self._night_vision: bool = False
        self._hover_pos: QPointF | None = None
        self._plot_rect = QRectF()

    def set_night_vision(self, enabled: bool) -> None:
        self._night_vision = bool(enabled)
        self.update()

    def set_data(
        self,
        data: HistogramBinData | None,
        *,
        signal_mean: float | None = None,
        bg_level: float | None = None,
    ) -> None:
        self._data = data
        self._sig_mean = signal_mean
        self._bg_level = bg_level
        self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        self._hover_pos = event.position()
        self.update()

    def leaveEvent(self, _event: Any) -> None:
        self._hover_pos = None
        self.update()

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pal = _chart_palette(self._night_vision)
        p.fillRect(self.rect(), pal["bg"])
        p.setPen(QPen(pal["border"], 1))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))

        if self._data is None or not self._data.bin_edges:
            p.setPen(pal["muted"])
            p.setFont(QFont("Segoe UI", 8.5))
            p.drawText(
                self.rect().adjusted(12, 0, -12, 0),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                "Belum ada data histogram. Buat Signal & Background ROI lalu klik Hitung Phase 1.",
            )
            return

        rect = QRectF(46, 26, max(30, self.width() - 58), max(30, self.height() - 56))
        self._plot_rect = rect
        edges = self._data.bin_edges
        s_den = self._data.signal_density
        b_den = self._data.background_density
        ymax = max(max(s_den, default=0.0), max(b_den, default=0.0), 1e-12) * 1.08
        xmin, xmax = edges[0], edges[-1]
        xspan = max(xmax - xmin, 1e-12)

        # Grid halus (3 garis horizontal)
        p.setPen(QPen(pal["grid"], 1, Qt.PenStyle.DotLine))
        for k in (1, 2):
            gy = rect.bottom() - (k / 3.0) * rect.height()
            p.drawLine(QPointF(rect.left(), gy), QPointF(rect.right(), gy))

        def _tx(v: float) -> float:
            return rect.left() + (v - xmin) / xspan * rect.width()

        def _ty(v: float) -> float:
            return rect.bottom() - (v / ymax) * rect.height()

        bg_fill = QColor(pal["bg_series"])
        bg_fill.setAlpha(85)
        sig_fill = QColor(pal["signal"])
        sig_fill.setAlpha(105)
        n = len(b_den)
        for i in range(n):
            x0, x1 = _tx(edges[i]), _tx(edges[i + 1])
            bw = max(1.0, x1 - x0)
            yb = _ty(b_den[i])
            p.fillRect(QRectF(x0, yb, bw, rect.bottom() - yb), bg_fill)
            ys = _ty(s_den[i])
            p.fillRect(QRectF(x0, ys, bw, rect.bottom() - ys), sig_fill)

        if self._bg_level is not None and xmin <= self._bg_level <= xmax:
            xb = _tx(self._bg_level)
            p.setPen(QPen(pal["bg_series"], 1.4, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(xb, rect.top()), QPointF(xb, rect.bottom()))
        if self._sig_mean is not None and xmin <= self._sig_mean <= xmax:
            xs = _tx(self._sig_mean)
            p.setPen(QPen(pal["signal"], 1.4, Qt.PenStyle.SolidLine))
            p.drawLine(QPointF(xs, rect.top()), QPointF(xs, rect.bottom()))

        # Sumbu & Label
        p.setPen(QPen(pal["border"], 1))
        p.drawLine(rect.bottomLeft(), rect.bottomRight())
        p.drawLine(rect.topLeft(), rect.bottomLeft())

        p.setFont(QFont("Segoe UI", 8, QFont.Weight.DemiBold))
        p.setPen(pal["text"])
        p.drawText(QRectF(rect.left(), 4, rect.width() * 0.65, 18), Qt.AlignmentFlag.AlignLeft, "Histogram Intensitas: Signal vs Background")
        p.setFont(QFont("Segoe UI", 7.5))
        p.setPen(pal["signal"])
        p.drawText(QRectF(rect.right() - 135, 5, 65, 16), Qt.AlignmentFlag.AlignRight, "■ Signal")
        p.setPen(pal["bg_series"])
        p.drawText(QRectF(rect.right() - 68, 5, 68, 16), Qt.AlignmentFlag.AlignRight, "■ Sky BG")

        p.setFont(QFont("Consolas", 7.5))
        p.setPen(pal["muted"])
        p.drawText(QRectF(2, rect.top() - 4, 40, 14), Qt.AlignmentFlag.AlignRight, f"{ymax:.2g}")
        p.drawText(QRectF(2, rect.bottom() - 10, 40, 14), Qt.AlignmentFlag.AlignRight, "0")
        p.drawText(QRectF(rect.left(), rect.bottom() + 2, 85, 14), Qt.AlignmentFlag.AlignLeft, f"{xmin:.4g}")
        p.drawText(QRectF(rect.right() - 85, rect.bottom() + 2, 85, 14), Qt.AlignmentFlag.AlignRight, f"{xmax:.4g}")
        p.setFont(QFont("Segoe UI", 7.5))
        p.drawText(QRectF(rect.left(), rect.bottom() + 14, rect.width(), 14), Qt.AlignmentFlag.AlignCenter, "Intensitas (unit sumber)")

        # Hover readout
        if self._hover_pos is not None and rect.contains(self._hover_pos) and n > 0:
            frac = max(0.0, min(0.9999, (self._hover_pos.x() - rect.left()) / max(1.0, rect.width())))
            bidx = min(n - 1, int(frac * n))
            p.setPen(QPen(pal["muted"], 1.0, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(self._hover_pos.x(), rect.top()), QPointF(self._hover_pos.x(), rect.bottom()))
            _draw_hover_box(
                p,
                self._hover_pos,
                rect,
                [
                    f"Bin: [{edges[bidx]:.4g}, {edges[bidx + 1]:.4g}]",
                    f"Signal px: {self._data.signal_counts[bidx]}",
                    f"Sky BG px: {self._data.background_counts[bidx]}",
                ],
                pal,
            )


class ThicknessProfileChart(QWidget):
    """Grafik profil ketebalan sabit interaktif (hover nilai presisi, klik sorot irisan di canvas)."""

    sample_clicked = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(175)
        self.setMouseTracking(True)
        self.setAccessibleName("Profil Ketebalan Sabit Sepanjang Centerline")
        self._result: ThicknessResult | None = None
        self._selected_idx: int | None = None
        self._hover_idx: int | None = None
        self._hover_pos: QPointF | None = None
        self._night_vision: bool = False
        self._plot_rect = QRectF()

    def set_night_vision(self, enabled: bool) -> None:
        self._night_vision = bool(enabled)
        self.update()

    def set_result(self, result: ThicknessResult | None) -> None:
        self._result = result
        self._selected_idx = None
        self._hover_idx = None
        self.update()

    def _nearest_sample_index(self, x_widget: float) -> int | None:
        if self._result is None or not self._result.samples:
            return None
        max_arc = max((s.arc_position_px for s in self._result.samples), default=1.0)
        frac = max(0.0, min(1.0, (x_widget - self._plot_rect.left()) / max(1.0, self._plot_rect.width())))
        target_arc = frac * max_arc
        best = min(self._result.samples, key=lambda s: abs(s.arc_position_px - target_arc))
        return best.sample_index

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        self._hover_pos = event.position()
        if self._plot_rect.contains(self._hover_pos):
            self._hover_idx = self._nearest_sample_index(self._hover_pos.x())
        else:
            self._hover_idx = None
        self.update()

    def leaveEvent(self, _event: Any) -> None:
        self._hover_pos = None
        self._hover_idx = None
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self._result is None or not self._result.samples or not self._plot_rect.contains(event.position()):
            return
        idx = self._nearest_sample_index(event.position().x())
        if idx is not None:
            self._selected_idx = idx
            self.sample_clicked.emit(idx)
            self.update()

    def mouseDoubleClickEvent(self, _event: QMouseEvent) -> None:
        self._selected_idx = None
        self.sample_clicked.emit(-1)
        self.update()

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pal = _chart_palette(self._night_vision)
        p.fillRect(self.rect(), pal["bg"])
        p.setPen(QPen(pal["border"], 1))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))

        if self._result is None or not self._result.samples:
            p.setPen(pal["muted"])
            p.setFont(QFont("Segoe UI", 8.5))
            p.drawText(
                self.rect().adjusted(12, 0, -12, 0),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                "Belum ada profil ketebalan. Jalankan Phase 2 (Morfometri) untuk memplot ketebalan sabit.",
            )
            return

        rect = QRectF(46, 26, max(30, self.width() - 58), max(30, self.height() - 56))
        self._plot_rect = rect
        samples = self._result.samples
        max_arc = max(samples[-1].arc_position_px, 1e-6)
        vals = [s.cross_section_width_px for s in samples if s.cross_section_width_px is not None]
        edts = [s.edt_width_px for s in samples if s.edt_width_px is not None]
        ymax = max(max(vals, default=1.0), max(edts, default=1.0), 1.0) * 1.12

        # Grid halus
        p.setPen(QPen(pal["grid"], 1, Qt.PenStyle.DotLine))
        for k in (1, 2):
            gy = rect.bottom() - (k / 3.0) * rect.height()
            p.drawLine(QPointF(rect.left(), gy), QPointF(rect.right(), gy))

        # Endpoint guard bands
        g = self._result.endpoint_guard_percent / 100.0
        guard_fill = QColor(148, 163, 184, 24)
        p.fillRect(QRectF(rect.left(), rect.top(), rect.width() * g, rect.height()), guard_fill)
        p.fillRect(QRectF(rect.right() - rect.width() * g, rect.top(), rect.width() * g, rect.height()), guard_fill)

        def _pt(arc: float, w: float) -> QPointF:
            return QPointF(
                rect.left() + (arc / max_arc) * rect.width(),
                rect.bottom() - (w / ymax) * rect.height(),
            )

        # EDT curve (putus-putus)
        edt_path = QPainterPath()
        started = False
        for s in samples:
            if s.edt_width_px is None:
                started = False
                continue
            pt = _pt(s.arc_position_px, s.edt_width_px)
            if not started:
                edt_path.moveTo(pt)
                started = True
            else:
                edt_path.lineTo(pt)
        p.setPen(QPen(pal["secondary"], 1.3, Qt.PenStyle.DashLine))
        p.drawPath(edt_path)

        # Cross-section curve (solid)
        cs_path = QPainterPath()
        started = False
        for s in samples:
            if not s.valid or s.cross_section_width_px is None:
                started = False
                continue
            pt = _pt(s.arc_position_px, s.cross_section_width_px)
            if not started:
                cs_path.moveTo(pt)
                started = True
            else:
                cs_path.lineTo(pt)
        p.setPen(QPen(pal["primary"], 2.0))
        p.drawPath(cs_path)

        # Selected marker
        if self._selected_idx is not None and 0 <= self._selected_idx < len(samples):
            sel = samples[self._selected_idx]
            if sel.cross_section_width_px is not None:
                pt = _pt(sel.arc_position_px, sel.cross_section_width_px)
                p.setBrush(QColor("#FACC15"))
                p.setPen(QPen(QColor("#0F172A"), 1.2))
                p.drawEllipse(pt, 4.5, 4.5)

        # Axes & Legend
        p.setPen(QPen(pal["border"], 1))
        p.drawLine(rect.bottomLeft(), rect.bottomRight())
        p.drawLine(rect.topLeft(), rect.bottomLeft())

        p.setFont(QFont("Segoe UI", 8, QFont.Weight.DemiBold))
        p.setPen(pal["text"])
        p.drawText(QRectF(rect.left(), 4, rect.width() * 0.62, 18), Qt.AlignmentFlag.AlignLeft, "Profil Ketebalan (px) — Klik untuk sorot")
        p.setFont(QFont("Segoe UI", 7.5))
        p.setPen(pal["primary"])
        p.drawText(QRectF(rect.right() - 150, 5, 85, 16), Qt.AlignmentFlag.AlignRight, "— Cross-Sec")
        p.setPen(pal["secondary"])
        p.drawText(QRectF(rect.right() - 62, 5, 62, 16), Qt.AlignmentFlag.AlignRight, "-- EDT")

        p.setFont(QFont("Consolas", 7.5))
        p.setPen(pal["muted"])
        p.drawText(QRectF(2, rect.top() - 4, 40, 14), Qt.AlignmentFlag.AlignRight, f"{ymax:.1f}")
        p.drawText(QRectF(2, rect.bottom() - 10, 40, 14), Qt.AlignmentFlag.AlignRight, "0")
        p.drawText(QRectF(rect.left(), rect.bottom() + 2, 70, 14), Qt.AlignmentFlag.AlignLeft, "0 px")
        p.drawText(QRectF(rect.right() - 80, rect.bottom() + 2, 80, 14), Qt.AlignmentFlag.AlignRight, f"{max_arc:.1f} px")
        p.setFont(QFont("Segoe UI", 7.5))
        p.drawText(QRectF(rect.left(), rect.bottom() + 14, rect.width(), 14), Qt.AlignmentFlag.AlignCenter, "Posisi Sepanjang Centerline (px)")

        # Hover crosshair & tooltip
        if self._hover_idx is not None and 0 <= self._hover_idx < len(samples) and self._hover_pos is not None:
            hs = samples[self._hover_idx]
            hx = rect.left() + (hs.arc_position_px / max_arc) * rect.width()
            p.setPen(QPen(pal["muted"], 1.0, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(hx, rect.top()), QPointF(hx, rect.bottom()))
            cs_txt = f"{hs.cross_section_width_px:.2f} px" if hs.cross_section_width_px is not None else "N/A"
            edt_txt = f"{hs.edt_width_px:.2f} px" if hs.edt_width_px is not None else "N/A"
            _draw_hover_box(
                p,
                self._hover_pos,
                rect,
                [
                    f"Busur: {hs.arc_position_px:.1f} px ({hs.arc_fraction * 100:.0f}%)",
                    f"Cross-Sec: {cs_txt}",
                    f"EDT Width: {edt_txt}",
                ],
                pal,
            )


class CurvatureResidualChart(QWidget):
    """Grafik gabungan Kelengkungan Lokal |κ(s)| & Residual Radial Circle Fit dengan hover readout."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(190)
        self.setMouseTracking(True)
        self.setAccessibleName("Grafik Kelengkungan Lokal dan Residual Radial")
        self._result: Phase3Result | None = None
        self._night_vision: bool = False
        self._hover_pos: QPointF | None = None
        self._r_top = QRectF()
        self._r_bot = QRectF()

    def set_night_vision(self, enabled: bool) -> None:
        self._night_vision = bool(enabled)
        self.update()

    def set_result(self, result: Phase3Result | None) -> None:
        self._result = result
        self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        self._hover_pos = event.position()
        self.update()

    def leaveEvent(self, _event: Any) -> None:
        self._hover_pos = None
        self.update()

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pal = _chart_palette(self._night_vision)
        p.fillRect(self.rect(), pal["bg"])
        p.setPen(QPen(pal["border"], 1))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))

        if self._result is None or not self._result.curvature.samples:
            p.setPen(pal["muted"])
            p.setFont(QFont("Segoe UI", 8.5))
            p.drawText(
                self.rect().adjusted(12, 0, -12, 0),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                "Belum ada profil kelengkungan. Jalankan Phase 3 (Geometri) untuk memplot |κ(s)| dan residual.",
            )
            return

        w = max(40, self.width() - 62)
        h_half = max(32, (self.height() - 62) / 2.0)
        r_top = QRectF(50, 22, w, h_half - 6)
        r_bot = QRectF(50, 22 + h_half + 18, w, h_half - 6)
        self._r_top = r_top
        self._r_bot = r_bot

        u = self._result.unit_label
        samps = self._result.curvature.samples
        max_s = max(samps[-1].arc_s, 1e-6)
        k_vals = [s.abs_kappa for s in samps]
        g_k = self._result.circle_fit.global_curvature
        k_max = max(max(k_vals, default=1e-4), g_k or 0.0, 1e-6) * 1.15

        # Panel atas: |kappa(s)| vs global 1/R
        p.setPen(QPen(pal["grid"], 1, Qt.PenStyle.DotLine))
        p.drawLine(QPointF(r_top.left(), r_top.center().y()), QPointF(r_top.right(), r_top.center().y()))
        k_path = QPainterPath()
        for i, s in enumerate(samps):
            pt = QPointF(
                r_top.left() + (s.arc_s / max_s) * r_top.width(),
                r_top.bottom() - (s.abs_kappa / k_max) * r_top.height(),
            )
            if i == 0:
                k_path.moveTo(pt)
            else:
                k_path.lineTo(pt)
        p.setPen(QPen(pal["accent"], 1.8))
        p.drawPath(k_path)
        if g_k is not None and math.isfinite(g_k):
            yg = r_top.bottom() - (g_k / k_max) * r_top.height()
            p.setPen(QPen(pal["primary"], 1.3, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(r_top.left(), yg), QPointF(r_top.right(), yg))

        p.setPen(QPen(pal["border"], 1))
        p.drawLine(r_top.bottomLeft(), r_top.bottomRight())
        p.drawLine(r_top.topLeft(), r_top.bottomLeft())

        # Panel bawah: Radial residuals
        res = self._result.circle_fit.residuals_signed
        rmax = 1.0
        if res:
            rmax = max(max(abs(v) for v in res), 1e-4) * 1.15
            ymid = r_bot.center().y()
            p.setPen(QPen(pal["border"], 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(r_bot.left(), ymid), QPointF(r_bot.right(), ymid))
            r_path = QPainterPath()
            n = len(res)
            for i, v in enumerate(res):
                pt = QPointF(
                    r_bot.left() + (i / max(1, n - 1)) * r_bot.width(),
                    ymid - (v / rmax) * (r_bot.height() * 0.46),
                )
                if i == 0:
                    r_path.moveTo(pt)
                else:
                    r_path.lineTo(pt)
            p.setPen(QPen(pal["signal"], 1.6))
            p.drawPath(r_path)
        p.setPen(QPen(pal["border"], 1))
        p.drawLine(r_bot.bottomLeft(), r_bot.bottomRight())
        p.drawLine(r_bot.topLeft(), r_bot.bottomLeft())

        # Judul & Skala Sumbu
        p.setFont(QFont("Segoe UI", 7.8, QFont.Weight.DemiBold))
        p.setPen(pal["text"])
        p.drawText(QRectF(r_top.left(), 4, r_top.width(), 16), Qt.AlignmentFlag.AlignLeft, f"Kelengkungan Lokal |κ(s)| (1/{u}) vs Global 1/R (--)")
        p.drawText(QRectF(r_bot.left(), r_bot.top() - 16, r_bot.width(), 16), Qt.AlignmentFlag.AlignLeft, f"Residual Radial Circle Fit ({u})")

        p.setFont(QFont("Consolas", 7.2))
        p.setPen(pal["muted"])
        p.drawText(QRectF(2, r_top.top() - 3, 44, 13), Qt.AlignmentFlag.AlignRight, f"{k_max:.2g}")
        p.drawText(QRectF(2, r_top.bottom() - 10, 44, 13), Qt.AlignmentFlag.AlignRight, "0")
        p.drawText(QRectF(2, r_bot.top() - 3, 44, 13), Qt.AlignmentFlag.AlignRight, f"+{rmax:.2g}")
        p.drawText(QRectF(2, r_bot.bottom() - 10, 44, 13), Qt.AlignmentFlag.AlignRight, f"-{rmax:.2g}")
        p.setFont(QFont("Segoe UI", 7.5))
        p.drawText(QRectF(r_bot.left(), r_bot.bottom() + 2, r_bot.width(), 14), Qt.AlignmentFlag.AlignCenter, f"Posisi Sepanjang Centerline (0 – {max_s:.1f} {u})")

        # Hover readout
        if self._hover_pos is not None and (r_top.contains(self._hover_pos) or r_bot.contains(self._hover_pos)):
            frac = max(0.0, min(1.0, (self._hover_pos.x() - r_top.left()) / max(1.0, r_top.width())))
            s_idx = min(len(samps) - 1, int(round(frac * (len(samps) - 1))))
            sm = samps[s_idx]
            p.setPen(QPen(pal["muted"], 1.0, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(self._hover_pos.x(), r_top.top()), QPointF(self._hover_pos.x(), r_bot.bottom()))
            r_loc_txt = f"{sm.local_radius:.1f} {u}" if sm.local_radius is not None else "Hampir lurus"
            lines = [
                f"s: {sm.arc_s:.1f} {u} ({sm.arc_fraction * 100:.0f}%)",
                f"|κ|: {sm.abs_kappa:.4g} 1/{u} | R_loc: {r_loc_txt}",
            ]
            if res:
                r_idx = min(len(res) - 1, int(round(frac * (len(res) - 1))))
                lines.append(f"Residual: {res[r_idx]:+.3f} {u}")
            _draw_hover_box(p, self._hover_pos, QRectF(r_top.left(), r_top.top(), r_top.width(), r_bot.bottom() - r_top.top()), lines, pal)
