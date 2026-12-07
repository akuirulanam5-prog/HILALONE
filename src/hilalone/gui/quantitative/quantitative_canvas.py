"""Canvas interaktif non-destruktif untuk Quantitative Hilal Analysis (Phase 1 + 2 + 3).

Mendukung zoom, pan, fit, 1:1, rotasi 90° CW/CCW, flip H/V, alat gambar ROI/Mask/Endpoint,
serta lapisan overlay ilmiah yang dapat dinyalakan/dimatikan secara independen tanpa
pernah mengubah array citra sumber.
"""

from __future__ import annotations

import math
from enum import Enum
from typing import Any

import numpy as np
from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QWheelEvent,
)
from PySide6.QtWidgets import QWidget

from hilalone.quantitative.phase2.models import Phase2Result
from hilalone.quantitative.phase3.models import Phase3Result
from hilalone.quantitative.roi import QuantitativeRoiSet, RoiKind, RoiRegion, RoiShapeType


class CanvasTool(str, Enum):
    """Alat interaktif pada canvas analisis kuantitatif."""

    PAN = "PAN"
    SIGNAL_POLYGON = "SIGNAL_POLYGON"
    SIGNAL_RECT = "SIGNAL_RECT"
    BG_RECT = "BG_RECT"
    BG_POLYGON = "BG_POLYGON"
    MASK_BRUSH = "MASK_BRUSH"
    MASK_ERASER = "MASK_ERASER"
    PICK_ENDPOINT_A = "PICK_ENDPOINT_A"
    PICK_ENDPOINT_B = "PICK_ENDPOINT_B"


def _array_to_display_qimage(data: np.ndarray) -> QImage:
    """Mengonversi array sumber ke QImage 8-bit khusus pratinjau layar tanpa mengubah array asli."""
    arr = np.asarray(data)
    if arr.dtype == np.uint8:
        vis = arr
    else:
        f = arr.astype(np.float64, copy=False)
        finite = np.isfinite(f)
        if np.any(finite):
            sample = f[finite]
            # Subsample cepat untuk persentil tampilan pada citra sangat besar
            if sample.size > 400_000:
                step = max(1, sample.size // 400_000)
                sample = sample[::step]
            lo, hi = float(np.percentile(sample, 1.0)), float(np.percentile(sample, 99.5))
            if hi <= lo:
                hi = lo + 1.0
            norm = np.clip((np.nan_to_num(f, nan=lo, posinf=hi, neginf=lo) - lo) / (hi - lo), 0.0, 1.0)
        else:
            norm = np.zeros_like(f)
        vis = np.round(norm * 255.0).astype(np.uint8)

    if vis.ndim == 2:
        c = np.ascontiguousarray(vis)
        h, w = c.shape
        return QImage(c.data, w, h, w, QImage.Format.Format_Grayscale8).copy()
    if vis.shape[2] >= 3:
        c = np.ascontiguousarray(vis[:, :, :3])
        h, w, _ = c.shape
        return QImage(c.data, w, h, w * 3, QImage.Format.Format_RGB888).copy()
    c = np.ascontiguousarray(vis[:, :, 0])
    h, w = c.shape
    return QImage(c.data, w, h, w, QImage.Format.Format_Grayscale8).copy()


class QuantitativeCanvas(QWidget):
    """Canvas interaktif berkinerja tinggi dengan overlay Phase 1/2/3 tersinkron penuh."""

    roi_created = Signal(object)  # RoiRegion
    mask_stroke = Signal(float, float, float, bool)  # x, y, radius, erase
    mask_stroke_finished = Signal()
    endpoint_picked = Signal(str, float, float)  # "A" | "B", x, y
    cursor_moved = Signal(float, float)  # koordinat citra sumber (x, y)
    zoom_changed = Signal(float)
    tool_cancelled = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(360, 280)

        self._src_w: int = 0
        self._src_h: int = 0
        self._base_pixmap: QPixmap | None = None
        self._mask_overlay_img: QImage | None = None

        # Transformasi tampilan non-destruktif
        self._zoom: float = 1.0
        self._pan = QPointF(0.0, 0.0)
        self._rot_steps_cw: int = 0  # 0, 1, 2, 3 (kelipatan 90° CW)
        self._flip_h: bool = False
        self._flip_v: bool = False
        self._fit_on_resize: bool = True

        # State interaksi
        self._tool: CanvasTool = CanvasTool.PAN
        self._brush_radius_px: float = 6.0
        self._dragging: bool = False
        self._panning: bool = False
        self._drag_start_widget = QPointF()
        self._drag_start_img = QPointF()
        self._drag_curr_img = QPointF()
        self._poly_points_img: list[tuple[float, float]] = []
        self._hover_img: tuple[float, float] | None = None

        # Data overlay non-destruktif
        self._roi_set: QuantitativeRoiSet | None = None
        self._phase2: Phase2Result | None = None
        self._phase3: Phase3Result | None = None
        self._manual_mask: np.ndarray | None = None
        self._selected_cs_index: int | None = None
        self._ahd_bbox: tuple[float, float, float, float] | None = None

        # Flag visibilitas overlay
        self.overlay_flags: dict[str, bool] = {
            "roi": True,
            "mask": True,
            "contour": True,
            "centerline": True,
            "cross_sections": True,
            "circle_fit": True,
            "reference_180": True,
            "chord_sagitta": True,
            "curvature_heatmap": False,
            "ellipse_fit": False,
            "tangents": False,
            "ahd_bbox": True,
        }
        self._night_vision: bool = False

    # ------------------------------------------------------------------
    # Data & Tema
    # ------------------------------------------------------------------
    def set_night_vision(self, enabled: bool) -> None:
        self._night_vision = bool(enabled)
        self.update()

    def set_source_image(self, data: np.ndarray, *, preserve_view: bool = False) -> None:
        h, w = int(data.shape[0]), int(data.shape[1])
        size_changed = (w != self._src_w) or (h != self._src_h)
        self._src_w = w
        self._src_h = h
        qimg = _array_to_display_qimage(data)
        self._base_pixmap = QPixmap.fromImage(qimg)
        if not preserve_view or size_changed:
            self._rot_steps_cw = 0
            self._flip_h = False
            self._flip_v = False
            self.fit_to_window()
        else:
            self.update()

    def set_roi_set(self, roi_set: QuantitativeRoiSet | None) -> None:
        self._roi_set = roi_set
        self.update()

    def set_ahd_bbox(self, bbox_xyxy: tuple[float, float, float, float] | None) -> None:
        self._ahd_bbox = bbox_xyxy
        self.update()

    def set_manual_mask(self, mask: np.ndarray | None) -> None:
        self._manual_mask = mask
        self._rebuild_mask_overlay()
        self.update()

    def set_phase2_result(self, result: Phase2Result | None) -> None:
        self._phase2 = result
        self._selected_cs_index = None
        self._rebuild_mask_overlay()
        self.update()

    def set_phase3_result(self, result: Phase3Result | None) -> None:
        self._phase3 = result
        self.update()

    def set_selected_cross_section(self, idx: int | None) -> None:
        self._selected_cs_index = None if (idx is not None and idx < 0) else idx
        self.update()

    def keyPressEvent(self, event: Any) -> None:
        if event.key() == Qt.Key.Key_Escape:
            if self._poly_points_img or self._tool != CanvasTool.PAN:
                self._poly_points_img.clear()
                self._dragging = False
                self.set_tool(CanvasTool.PAN)
                self.tool_cancelled.emit()
                event.accept()
                return
        super().keyPressEvent(event)

    def set_tool(self, tool: CanvasTool) -> None:
        self._tool = tool
        self._poly_points_img.clear()
        self._dragging = False
        if tool == CanvasTool.PAN:
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        else:
            self.setCursor(Qt.CursorShape.CrossCursor)
        self.update()

    def set_brush_radius(self, radius_px: float) -> None:
        self._brush_radius_px = max(1.0, float(radius_px))
        self.update()

    def set_overlay_flag(self, key: str, visible: bool) -> None:
        self.overlay_flags[key] = bool(visible)
        self.update()

    def _rebuild_mask_overlay(self) -> None:
        mask = None
        if self._manual_mask is not None and self._manual_mask.shape == (self._src_h, self._src_w):
            mask = self._manual_mask
        elif self._phase2 is not None and self._phase2.primary_mask.shape == (self._src_h, self._src_w):
            mask = self._phase2.primary_mask

        if mask is None or not np.any(mask):
            self._mask_overlay_img = None
            return

        rgba = np.zeros((self._src_h, self._src_w, 4), dtype=np.uint8)
        if self._night_vision:
            rgba[mask] = (235, 90, 90, 88)
        else:
            rgba[mask] = (56, 189, 248, 88)
        c = np.ascontiguousarray(rgba)
        self._mask_overlay_img = QImage(
            c.data, self._src_w, self._src_h, self._src_w * 4, QImage.Format.Format_RGBA8888
        ).copy()

    # ------------------------------------------------------------------
    # Transformasi Viewer Non-Destruktif (Zoom, Pan, Rotate 90°, Flip)
    # ------------------------------------------------------------------
    def _display_dims(self) -> tuple[float, float]:
        if self._rot_steps_cw % 2 == 1:
            return float(self._src_h), float(self._src_w)
        return float(self._src_w), float(self._src_h)

    def fit_to_window(self) -> None:
        if self._src_w <= 0 or self._src_h <= 0:
            return
        dw, dh = self._display_dims()
        vw = max(10.0, float(self.width() - 16))
        vh = max(10.0, float(self.height() - 16))
        self._zoom = max(0.05, min(vw / dw, vh / dh))
        self._pan = QPointF(0.0, 0.0)
        self._fit_on_resize = True
        self.zoom_changed.emit(self._zoom)
        self.update()

    def zoom_one_to_one(self) -> None:
        self._zoom = 1.0
        self._pan = QPointF(0.0, 0.0)
        self._fit_on_resize = False
        self.zoom_changed.emit(self._zoom)
        self.update()

    def zoom_by(self, factor: float) -> None:
        self._zoom = max(0.05, min(32.0, self._zoom * factor))
        self._fit_on_resize = False
        self.zoom_changed.emit(self._zoom)
        self.update()

    def rotate_cw(self) -> None:
        self._rot_steps_cw = (self._rot_steps_cw + 1) % 4
        self.update()

    def rotate_ccw(self) -> None:
        self._rot_steps_cw = (self._rot_steps_cw - 1) % 4
        self.update()

    def toggle_flip_h(self) -> None:
        self._flip_h = not self._flip_h
        self.update()

    def toggle_flip_v(self) -> None:
        self._flip_v = not self._flip_v
        self.update()

    def image_to_widget(self, ix: float, iy: float) -> QPointF:
        """Memetakan koordinat citra sumber (ix, iy) ke koordinat widget mengikuti zoom/pan/rotate/flip."""
        if self._src_w <= 0 or self._src_h <= 0:
            return QPointF(0.0, 0.0)
        # Pusat citra sumber
        dx = ix - 0.5 * self._src_w
        dy = iy - 0.5 * self._src_h
        # Rotasi CW
        r = self._rot_steps_cw % 4
        if r == 1:
            dx, dy = -dy, dx
        elif r == 2:
            dx, dy = -dx, -dy
        elif r == 3:
            dx, dy = dy, -dx
        # Flip
        if self._flip_h:
            dx = -dx
        if self._flip_v:
            dy = -dy
        wx = 0.5 * self.width() + self._pan.x() + dx * self._zoom
        wy = 0.5 * self.height() + self._pan.y() + dy * self._zoom
        return QPointF(wx, wy)

    def widget_to_image(self, pos: QPointF) -> tuple[float, float]:
        """Invers eksak dari ``image_to_widget``: koordinat widget -> koordinat citra sumber."""
        if self._src_w <= 0 or self._src_h <= 0 or self._zoom <= 1e-9:
            return (0.0, 0.0)
        dx = (pos.x() - 0.5 * self.width() - self._pan.x()) / self._zoom
        dy = (pos.y() - 0.5 * self.height() - self._pan.y()) / self._zoom
        if self._flip_h:
            dx = -dx
        if self._flip_v:
            dy = -dy
        # Invers rotasi CW
        r = self._rot_steps_cw % 4
        if r == 1:
            dx, dy = dy, -dx
        elif r == 2:
            dx, dy = -dx, -dy
        elif r == 3:
            dx, dy = -dy, dx
        return (dx + 0.5 * self._src_w, dy + 0.5 * self._src_h)

    def resizeEvent(self, event: Any) -> None:
        super().resizeEvent(event)
        if self._fit_on_resize and self._src_w > 0:
            self.fit_to_window()

    # ------------------------------------------------------------------
    # Event Mouse
    # ------------------------------------------------------------------
    def wheelEvent(self, event: QWheelEvent) -> None:
        if self._src_w <= 0:
            return
        delta = event.angleDelta().y()
        if delta == 0:
            return
        factor = 1.18 if delta > 0 else (1.0 / 1.18)
        mouse_pos = event.position()
        before_img = self.widget_to_image(mouse_pos)
        self._zoom = max(0.05, min(32.0, self._zoom * factor))
        self._fit_on_resize = False
        after_w = self.image_to_widget(before_img[0], before_img[1])
        self._pan += mouse_pos - after_w
        self.zoom_changed.emit(self._zoom)
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self._src_w <= 0:
            return
        pos = event.position()
        ix, iy = self.widget_to_image(pos)

        # Pan dengan middle button atau mode PAN
        if event.button() == Qt.MouseButton.MiddleButton or (
            event.button() == Qt.MouseButton.LeftButton and self._tool == CanvasTool.PAN
        ):
            self._panning = True
            self._drag_start_widget = pos
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return

        # Klik kanan menutup poligon yang sedang digambar
        if event.button() == Qt.MouseButton.RightButton and self._poly_points_img:
            self._finish_polygon()
            return

        if event.button() != Qt.MouseButton.LeftButton:
            return

        if self._tool in (CanvasTool.SIGNAL_RECT, CanvasTool.BG_RECT):
            self._dragging = True
            self._drag_start_img = QPointF(ix, iy)
            self._drag_curr_img = QPointF(ix, iy)
            self.update()
        elif self._tool in (CanvasTool.SIGNAL_POLYGON, CanvasTool.BG_POLYGON):
            self._poly_points_img.append((ix, iy))
            self.update()
        elif self._tool in (CanvasTool.MASK_BRUSH, CanvasTool.MASK_ERASER):
            self._dragging = True
            self.mask_stroke.emit(ix, iy, self._brush_radius_px, self._tool == CanvasTool.MASK_ERASER)
            self.update()
        elif self._tool == CanvasTool.PICK_ENDPOINT_A:
            self.endpoint_picked.emit("A", ix, iy)
        elif self._tool == CanvasTool.PICK_ENDPOINT_B:
            self.endpoint_picked.emit("B", ix, iy)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if self._tool in (CanvasTool.SIGNAL_POLYGON, CanvasTool.BG_POLYGON) and len(self._poly_points_img) >= 3:
            self._finish_polygon()
            return
        super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._src_w <= 0:
            return
        pos = event.position()
        ix, iy = self.widget_to_image(pos)
        self._hover_img = (ix, iy)
        self.cursor_moved.emit(ix, iy)

        if self._panning:
            delta = pos - self._drag_start_widget
            self._pan += delta
            self._drag_start_widget = pos
            self._fit_on_resize = False
            self.update()
            return

        if self._dragging:
            if self._tool in (CanvasTool.SIGNAL_RECT, CanvasTool.BG_RECT):
                self._drag_curr_img = QPointF(ix, iy)
                self.update()
            elif self._tool in (CanvasTool.MASK_BRUSH, CanvasTool.MASK_ERASER):
                self.mask_stroke.emit(ix, iy, self._brush_radius_px, self._tool == CanvasTool.MASK_ERASER)
                self.update()
        elif self._poly_points_img or self._tool in (CanvasTool.MASK_BRUSH, CanvasTool.MASK_ERASER):
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._panning:
            self._panning = False
            self.setCursor(
                Qt.CursorShape.OpenHandCursor if self._tool == CanvasTool.PAN else Qt.CursorShape.CrossCursor
            )
            return

        if not self._dragging:
            return
        self._dragging = False
        if self._tool in (CanvasTool.SIGNAL_RECT, CanvasTool.BG_RECT):
            x0 = min(self._drag_start_img.x(), self._drag_curr_img.x())
            y0 = min(self._drag_start_img.y(), self._drag_curr_img.y())
            rw = abs(self._drag_curr_img.x() - self._drag_start_img.x())
            rh = abs(self._drag_curr_img.y() - self._drag_start_img.y())
            if rw >= 2.0 and rh >= 2.0:
                kind = RoiKind.SIGNAL if self._tool == CanvasTool.SIGNAL_RECT else RoiKind.BACKGROUND
                roi = RoiRegion(
                    region_id="S1" if kind == RoiKind.SIGNAL else "",
                    kind=kind,
                    shape_type=RoiShapeType.RECTANGLE,
                    rect=(x0, y0, rw, rh),
                    label="Signal ROI" if kind == RoiKind.SIGNAL else "",
                )
                self.roi_created.emit(roi)
            self.update()
        elif self._tool in (CanvasTool.MASK_BRUSH, CanvasTool.MASK_ERASER):
            self.mask_stroke_finished.emit()

    def _finish_polygon(self) -> None:
        if len(self._poly_points_img) >= 3:
            kind = RoiKind.SIGNAL if self._tool == CanvasTool.SIGNAL_POLYGON else RoiKind.BACKGROUND
            roi = RoiRegion(
                region_id="S1" if kind == RoiKind.SIGNAL else "",
                kind=kind,
                shape_type=RoiShapeType.POLYGON,
                polygon=tuple(self._poly_points_img),
                label="Signal Polygon" if kind == RoiKind.SIGNAL else "",
            )
            self._poly_points_img.clear()
            self.roi_created.emit(roi)
        else:
            self._poly_points_img.clear()
        self.update()

    # ------------------------------------------------------------------
    # Painting (Citra + Seluruh Overlay Non-Destruktif)
    # ------------------------------------------------------------------
    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, self._zoom < 2.0)

        bg_col = QColor("#120608") if self._night_vision else QColor("#090e1a")
        p.fillRect(self.rect(), bg_col)

        if self._base_pixmap is None or self._src_w <= 0:
            p.setPen(QColor("#a87878") if self._night_vision else QColor("#7f94b0"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Belum ada citra aktif untuk analisis kuantitatif.")
            return

        # 1. Gambar citra dasar + mask overlay dalam transformasi viewer
        p.save()
        p.translate(0.5 * self.width() + self._pan.x(), 0.5 * self.height() + self._pan.y())
        p.scale(
            self._zoom * (-1.0 if self._flip_h else 1.0),
            self._zoom * (-1.0 if self._flip_v else 1.0),
        )
        p.rotate(90.0 * self._rot_steps_cw)
        p.translate(-0.5 * self._src_w, -0.5 * self._src_h)
        p.drawPixmap(0, 0, self._base_pixmap)
        if self.overlay_flags.get("mask", True) and self._mask_overlay_img is not None:
            p.drawImage(0, 0, self._mask_overlay_img)
        p.restore()

        # 2. AHD Reference BBox (hanya sebagai referensi visual, BUKAN mask morfometri)
        if self.overlay_flags.get("ahd_bbox", True) and self._ahd_bbox is not None:
            x1, y1, x2, y2 = self._ahd_bbox
            pen = QPen(QColor("#ff9999") if self._night_vision else QColor("#facc15"), 1.5, Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            poly = QPolygonF([
                self.image_to_widget(x1, y1),
                self.image_to_widget(x2, y1),
                self.image_to_widget(x2, y2),
                self.image_to_widget(x1, y2),
            ])
            p.drawPolygon(poly)

        # 3. Phase 1 ROIs (Signal & Background B1..Bn)
        if self.overlay_flags.get("roi", True) and self._roi_set is not None:
            if self._roi_set.signal_roi is not None and self._roi_set.signal_roi.enabled:
                self._draw_roi(p, self._roi_set.signal_roi, is_signal=True)
            for bg in self._roi_set.background_rois:
                if bg.enabled:
                    self._draw_roi(p, bg, is_signal=False)

        # 4. Phase 2 Overlays (Kontur, Irisan Ketebalan, Centerline, Endpoints, Centroid)
        if self._phase2 is not None:
            self._draw_phase2_overlays(p)

        # 5. Phase 3 Overlays (Fitted Circle, 180° Ref, Chord/Sagitta, Curvature Heatmap, Ellipse, Tangents)
        if self._phase3 is not None:
            self._draw_phase3_overlays(p)

        # 6. Pratinjau interaktif gambar ROI / kuas
        if self._dragging and self._tool in (CanvasTool.SIGNAL_RECT, CanvasTool.BG_RECT):
            col = QColor("#22c55e") if self._tool == CanvasTool.SIGNAL_RECT else QColor("#38bdf8")
            p.setPen(QPen(col, 1.8, Qt.PenStyle.DashLine))
            x0, y0 = self._drag_start_img.x(), self._drag_start_img.y()
            x1, y1 = self._drag_curr_img.x(), self._drag_curr_img.y()
            poly = QPolygonF([
                self.image_to_widget(x0, y0),
                self.image_to_widget(x1, y0),
                self.image_to_widget(x1, y1),
                self.image_to_widget(x0, y1),
            ])
            p.drawPolygon(poly)

        if self._poly_points_img:
            col = QColor("#22c55e") if self._tool == CanvasTool.SIGNAL_POLYGON else QColor("#38bdf8")
            p.setPen(QPen(col, 1.8))
            wpts = [self.image_to_widget(x, y) for x, y in self._poly_points_img]
            if self._hover_img is not None:
                wpts.append(self.image_to_widget(self._hover_img[0], self._hover_img[1]))
            for i in range(len(wpts) - 1):
                p.drawLine(wpts[i], wpts[i + 1])
            for pt in wpts[:-1]:
                p.setBrush(col)
                p.drawEllipse(pt, 3.5, 3.5)

        if self._tool in (CanvasTool.MASK_BRUSH, CanvasTool.MASK_ERASER) and self._hover_img is not None:
            c = self.image_to_widget(self._hover_img[0], self._hover_img[1])
            rad = max(2.0, self._brush_radius_px * self._zoom)
            col = QColor("#ef4444") if self._tool == CanvasTool.MASK_ERASER else QColor("#38bdf8")
            p.setPen(QPen(col, 1.4, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(c, rad, rad)

        # 7. Legenda ringkas non-intrusif di sudut kanan atas saat overlay aktif
        self._draw_compact_legend(p)

    def _draw_compact_legend(self, p: QPainter) -> None:
        items: list[tuple[QColor, str]] = []
        if self.overlay_flags.get("roi", True) and self._roi_set is not None:
            if self._roi_set.signal_roi is not None:
                items.append((QColor("#ff7b7b") if self._night_vision else QColor("#22c55e"), "Signal ROI"))
            if self._roi_set.background_rois:
                items.append((QColor("#d9a16c") if self._night_vision else QColor("#38bdf8"), "Sky BG"))
        if self._phase2 is not None and self.overlay_flags.get("centerline", True):
            items.append((QColor("#ff5252") if self._night_vision else QColor("#fb923c"), "Centerline"))
        if self._phase3 is not None and self._phase3.circle_fit.success:
            if self.overlay_flags.get("circle_fit", True):
                items.append((QColor("#d98b8b") if self._night_vision else QColor("#38bdf8"), "Circle Fit"))
            if self.overlay_flags.get("reference_180", True):
                items.append((QColor("#c084fc"), "Ref 180°"))
        if not items:
            return

        p.setFont(QFont("Segoe UI", 7.8))
        fm = p.fontMetrics()
        max_w = max(fm.horizontalAdvance(lbl) for _, lbl in items) + 26
        row_h = 15
        box_h = len(items) * row_h + 10
        x = self.width() - max_w - 10
        y = 10
        bg = QColor(24, 8, 10, 195) if self._night_vision else QColor(11, 18, 32, 195)
        bdr = QColor("#4d1e23") if self._night_vision else QColor("#1e3150")
        txt = QColor("#f0c4c4") if self._night_vision else QColor("#e2e8f0")
        p.setBrush(bg)
        p.setPen(QPen(bdr, 1.0))
        p.drawRoundedRect(QRectF(x, y, max_w, box_h), 4, 4)
        for idx, (col, lbl) in enumerate(items):
            cy = y + 12 + idx * row_h
            p.setPen(QPen(col, 2.5))
            p.drawLine(QPointF(x + 8, cy), QPointF(x + 17, cy))
            p.setPen(txt)
            p.drawText(QPointF(x + 22, cy + 3), lbl)

    def _draw_roi(self, p: QPainter, roi: RoiRegion, *, is_signal: bool) -> None:
        if self._night_vision:
            col = QColor("#ff7b7b") if is_signal else QColor("#d9a16c")
        else:
            col = QColor("#22c55e") if is_signal else QColor("#38bdf8")
        fill = QColor(col)
        fill.setAlpha(36)
        p.setPen(QPen(col, 2.0))
        p.setBrush(QBrush(fill))

        label_pt: QPointF | None = None
        if roi.shape_type == RoiShapeType.RECTANGLE and roi.rect is not None:
            rx, ry, rw, rh = roi.rect
            poly = QPolygonF([
                self.image_to_widget(rx, ry),
                self.image_to_widget(rx + rw, ry),
                self.image_to_widget(rx + rw, ry + rh),
                self.image_to_widget(rx, ry + rh),
            ])
            p.drawPolygon(poly)
            label_pt = self.image_to_widget(rx, ry)
        elif roi.shape_type == RoiShapeType.POLYGON and len(roi.polygon) >= 3:
            poly = QPolygonF([self.image_to_widget(x, y) for x, y in roi.polygon])
            p.drawPolygon(poly)
            label_pt = poly.at(0)

        if label_pt is not None:
            p.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
            p.setPen(col)
            p.drawText(label_pt + QPointF(4, -5), roi.label or roi.region_id)

    def _draw_phase2_overlays(self, p: QPainter) -> None:
        p2 = self._phase2
        if p2 is None:
            return
        if self.overlay_flags.get("contour", True) and p2.contours_xy:
            col = QColor("#ffa8a8") if self._night_vision else QColor("#fde047")
            p.setPen(QPen(col, 1.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            for cnt in p2.contours_xy:
                if len(cnt) >= 2:
                    poly = QPolygonF([self.image_to_widget(x, y) for x, y in cnt])
                    p.drawPolygon(poly)

        if self.overlay_flags.get("cross_sections", True) and p2.thickness:
            for s in p2.thickness.samples:
                if not s.valid or s.p_pos_xy is None or s.p_neg_xy is None:
                    continue
                is_sel = self._selected_cs_index == s.sample_index
                col = QColor("#ffffff") if is_sel else (QColor("#e88a68") if self._night_vision else QColor("#38bdf8"))
                p.setPen(QPen(col, 2.6 if is_sel else 1.1))
                p.drawLine(
                    self.image_to_widget(s.p_pos_xy[0], s.p_pos_xy[1]),
                    self.image_to_widget(s.p_neg_xy[0], s.p_neg_xy[1]),
                )

        if self.overlay_flags.get("centerline", True) and p2.centerline and len(p2.centerline.points_xy) >= 2:
            cl = p2.centerline
            if not self.overlay_flags.get("curvature_heatmap", False):
                path = QPainterPath()
                first = self.image_to_widget(cl.points_xy[0][0], cl.points_xy[0][1])
                path.moveTo(first)
                for x, y in cl.points_xy[1:]:
                    path.lineTo(self.image_to_widget(x, y))
                col = QColor("#ff5252") if self._night_vision else QColor("#fb923c")
                p.setPen(QPen(col, 2.2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(path)

            if cl.endpoint_a:
                pa = self.image_to_widget(cl.endpoint_a[0], cl.endpoint_a[1])
                p.setPen(QPen(QColor("#0f172a"), 1.5))
                p.setBrush(QColor("#4ade80"))
                p.drawEllipse(pa, 5.0, 5.0)
                p.setPen(QColor("#4ade80"))
                p.drawText(pa + QPointF(7, -4), "A")
            if cl.endpoint_b:
                pb = self.image_to_widget(cl.endpoint_b[0], cl.endpoint_b[1])
                p.setPen(QPen(QColor("#0f172a"), 1.5))
                p.setBrush(QColor("#f97316"))
                p.drawEllipse(pb, 5.0, 5.0)
                p.setPen(QColor("#f97316"))
                p.drawText(pb + QPointF(7, -4), "B")

        if self.overlay_flags.get("centerline", True) and p2.dimensions and p2.dimensions.centroid_xy:
            c = self.image_to_widget(p2.dimensions.centroid_xy[0], p2.dimensions.centroid_xy[1])
            p.setPen(QPen(QColor("#ffffff"), 1.6))
            p.drawLine(c + QPointF(-5, 0), c + QPointF(5, 0))
            p.drawLine(c + QPointF(0, -5), c + QPointF(0, 5))

    def _draw_phase3_overlays(self, p: QPainter) -> None:
        p3 = self._phase3
        if p3 is None:
            return
        cf = p3.circle_fit
        ag = p3.arc_geometry

        # Fitted circle & 180° reference semicircle
        if cf.success and cf.center_img_xy and cf.radius_px and cf.radius_px < 100_000.0:
            cx, cy = cf.center_img_xy
            r = cf.radius_px
            if self.overlay_flags.get("circle_fit", True):
                path = QPainterPath()
                steps = 180
                for i in range(steps + 1):
                    ang = 2.0 * math.pi * i / steps
                    wpt = self.image_to_widget(cx + r * math.cos(ang), cy + r * math.sin(ang))
                    if i == 0:
                        path.moveTo(wpt)
                    else:
                        path.lineTo(wpt)
                col = QColor("#d98b8b") if self._night_vision else QColor("#38bdf8")
                p.setPen(QPen(col, 1.5, Qt.PenStyle.DashLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(path)

                # Pusat lingkaran
                c_w = self.image_to_widget(cx, cy)
                p.setPen(QPen(col, 1.5))
                p.drawLine(c_w + QPointF(-6, 0), c_w + QPointF(6, 0))
                p.drawLine(c_w + QPointF(0, -6), c_w + QPointF(0, 6))

            # 180° Reference Semicircle berpusat pada midpoint busur
            if (
                self.overlay_flags.get("reference_180", True)
                and ag.start_angle_rad is not None
                and ag.end_angle_rad is not None
            ):
                mid_ang = 0.5 * (ag.start_angle_rad + ag.end_angle_rad)
                ref_path = QPainterPath()
                for i in range(61):
                    # Ingat y_cart = -y_img -> y_img = cy - r * sin(phi)
                    phi = (mid_ang - 0.5 * math.pi) + math.pi * (i / 60.0)
                    wpt = self.image_to_widget(cx + r * math.cos(phi), cy - r * math.sin(phi))
                    if i == 0:
                        ref_path.moveTo(wpt)
                    else:
                        ref_path.lineTo(wpt)
                p.setPen(QPen(QColor("#c084fc"), 2.0, Qt.PenStyle.DotLine))
                p.drawPath(ref_path)

        # Chord & Sagitta
        pts = p3.prepared.smoothed_img_xy
        if self.overlay_flags.get("chord_sagitta", True) and len(pts) >= 2:
            w0 = self.image_to_widget(pts[0][0], pts[0][1])
            w1 = self.image_to_widget(pts[-1][0], pts[-1][1])
            p.setPen(QPen(QColor("#22c55e"), 1.6, Qt.PenStyle.DashDotLine))
            p.drawLine(w0, w1)
            # Garis sagitta dari titik tengah chord ke titik tengah busur
            mid_chord = QPointF(0.5 * (w0.x() + w1.x()), 0.5 * (w0.y() + w1.y()))
            mid_arc_pt = pts[len(pts) // 2]
            w_mid = self.image_to_widget(mid_arc_pt[0], mid_arc_pt[1])
            p.setPen(QPen(QColor("#eab308"), 1.6))
            p.drawLine(mid_chord, w_mid)

        # Curvature Heatmap sepanjang centerline
        if self.overlay_flags.get("curvature_heatmap", False) and len(p3.curvature.samples) >= 2:
            ks = [s.abs_kappa for s in p3.curvature.samples]
            k_max = max(ks) if ks else 1.0
            k_max = max(k_max, 1e-9)
            for i in range(len(p3.curvature.samples) - 1):
                s0 = p3.curvature.samples[i]
                s1 = p3.curvature.samples[i + 1]
                t = min(1.0, max(0.0, s0.abs_kappa / k_max))
                col = QColor.fromHsv(int((1.0 - t) * 210), 230, 245)
                p.setPen(QPen(col, 3.2))
                p.drawLine(
                    self.image_to_widget(s0.img_xy[0], s0.img_xy[1]),
                    self.image_to_widget(s1.img_xy[0], s1.img_xy[1]),
                )

        # Ellipse Fit Overlay
        ef = p3.ellipse_fit
        if self.overlay_flags.get("ellipse_fit", False) and ef.success and ef.center_img_xy and ef.semi_major_a and ef.semi_minor_b:
            ecx, ecy = ef.center_img_xy
            sx = float(p3.config.calibration.scale_x) if p3.config.calibration.enabled else 1.0
            sy = float(p3.config.calibration.scale_y) if p3.config.calibration.enabled else 1.0
            ang_rad = math.radians(ef.angle_deg or 0.0)
            ca, sa = math.cos(ang_rad), math.sin(ang_rad)
            epath = QPainterPath()
            for i in range(121):
                t = 2.0 * math.pi * i / 120.0
                lx = ef.semi_major_a * math.cos(t)
                ly = ef.semi_minor_b * math.sin(t)
                wx = (lx * ca - ly * sa) / sx
                wy = -(lx * sa + ly * ca) / sy
                wpt = self.image_to_widget(ecx + wx, ecy + wy)
                if i == 0:
                    epath.moveTo(wpt)
                else:
                    epath.lineTo(wpt)
            p.setPen(QPen(QColor("#f472b6"), 1.5, Qt.PenStyle.DashLine))
            p.drawPath(epath)

        # Endpoint Tangents
        tg = p3.tangents
        if self.overlay_flags.get("tangents", False) and len(pts) >= 2:
            vec_len = max(20.0, min(80.0, 0.2 * p3.prepared.total_length))
            p.setPen(QPen(QColor("#a78bfa"), 2.0))
            if tg.tangent_a_img is not None:
                p0 = pts[0]
                p.drawLine(
                    self.image_to_widget(p0[0], p0[1]),
                    self.image_to_widget(p0[0] + tg.tangent_a_img[0] * vec_len, p0[1] + tg.tangent_a_img[1] * vec_len),
                )
            if tg.tangent_b_img is not None:
                pn = pts[-1]
                p.drawLine(
                    self.image_to_widget(pn[0], pn[1]),
                    self.image_to_widget(pn[0] + tg.tangent_b_img[0] * vec_len, pn[1] + tg.tangent_b_img[1] * vec_len),
                )
