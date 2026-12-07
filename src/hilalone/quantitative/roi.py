"""Infrastruktur ROI & Mask non-destruktif terpadu untuk Quantitative Hilal Analysis (Phase 1–3).

Mendukung:
  * Signal ROI (Polygon, Rectangle, Brush/Mask)
  * Multiple Background ROI (B1, B2, B3, ...) berupa Polygon atau Rectangle
  * Rasterisasi efisien pada bounding crop atau dimensi penuh ``(H, W)``
  * Deteksi overlap antara Signal ROI dan Background ROI
  * Serialisasi geometri ROI ke/dari JSON untuk reprodusibilitas
  * Transformasi koordinat presisi (rotasi 90° CW/CCW & flip H/V)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import cv2
import numpy as np


class RoiKind(str, Enum):
    """Peran region dalam analisis kuantitatif."""

    SIGNAL = "SIGNAL"
    BACKGROUND = "BACKGROUND"


class RoiShapeType(str, Enum):
    """Bentuk geometri ROI."""

    RECTANGLE = "RECTANGLE"
    POLYGON = "POLYGON"
    MASK = "MASK"


@dataclass(frozen=True)
class RoiRegion:
    """Satu wilayah ROI non-destruktif dalam koordinat piksel citra sumber."""

    region_id: str
    kind: RoiKind
    shape_type: RoiShapeType
    rect: tuple[float, float, float, float] | None = None  # (x, y, w, h)
    polygon: tuple[tuple[float, float], ...] = ()  # ((x0, y0), ...)
    mask: np.ndarray | None = None  # Optional boolean mask (H, W) atau crop
    mask_offset: tuple[int, int] = (0, 0)  # (ox, oy) jika mask berupa crop
    label: str = ""
    enabled: bool = True

    def bounding_box(self, width: int, height: int) -> tuple[int, int, int, int] | None:
        """Mengembalikan bounding box piksel integer ``(x0, y0, x1, y1)`` di dalam batas citra."""
        if width <= 0 or height <= 0:
            return None
        if self.shape_type == RoiShapeType.RECTANGLE and self.rect is not None:
            rx, ry, rw, rh = self.rect
            x0 = max(0, min(width, int(np.floor(min(rx, rx + rw)))))
            x1 = max(0, min(width, int(np.ceil(max(rx, rx + rw)))))
            y0 = max(0, min(height, int(np.floor(min(ry, ry + rh)))))
            y1 = max(0, min(height, int(np.ceil(max(ry, ry + rh)))))
            return (x0, y0, x1, y1) if (x1 > x0 and y1 > y0) else None

        if self.shape_type == RoiShapeType.POLYGON and len(self.polygon) >= 3:
            pts = np.asarray(self.polygon, dtype=np.float64)
            x0 = max(0, min(width, int(np.floor(np.min(pts[:, 0])))))
            x1 = max(0, min(width, int(np.ceil(np.max(pts[:, 0])) + 1)))
            y0 = max(0, min(height, int(np.floor(np.min(pts[:, 1])))))
            y1 = max(0, min(height, int(np.ceil(np.max(pts[:, 1])) + 1)))
            return (x0, y0, x1, y1) if (x1 > x0 and y1 > y0) else None

        if self.shape_type == RoiShapeType.MASK and self.mask is not None and self.mask.size > 0:
            ys, xs = np.nonzero(self.mask)
            if xs.size == 0:
                return None
            ox, oy = self.mask_offset
            x0 = max(0, min(width, int(xs.min()) + ox))
            x1 = max(0, min(width, int(xs.max()) + ox + 1))
            y0 = max(0, min(height, int(ys.min()) + oy))
            y1 = max(0, min(height, int(ys.max()) + oy + 1))
            return (x0, y0, x1, y1) if (x1 > x0 and y1 > y0) else None
        return None

    def is_out_of_bounds(self, width: int, height: int) -> bool:
        """Memeriksa apakah ROI melampaui batas citra sumber."""
        if self.shape_type == RoiShapeType.RECTANGLE and self.rect is not None:
            rx, ry, rw, rh = self.rect
            x0, x1 = min(rx, rx + rw), max(rx, rx + rw)
            y0, y1 = min(ry, ry + rh), max(ry, ry + rh)
            return x0 < 0 or y0 < 0 or x1 > width or y1 > height
        if self.shape_type == RoiShapeType.POLYGON and self.polygon:
            pts = np.asarray(self.polygon, dtype=np.float64)
            return bool(
                np.any(pts[:, 0] < 0)
                or np.any(pts[:, 1] < 0)
                or np.any(pts[:, 0] > width)
                or np.any(pts[:, 1] > height)
            )
        return False

    def touches_border(self, width: int, height: int) -> bool:
        """Memeriksa apakah ROI menyentuh tepi citra."""
        bb = self.bounding_box(width, height)
        if bb is None:
            return False
        x0, y0, x1, y1 = bb
        return x0 <= 0 or y0 <= 0 or x1 >= width or y1 >= height

    def to_mask(self, height: int, width: int) -> np.ndarray:
        """Merasterisasi ROI menjadi mask boolean 2D ``(height, width)`` tanpa mengubah citra sumber."""
        out = np.zeros((height, width), dtype=bool)
        if height <= 0 or width <= 0:
            return out

        if self.shape_type == RoiShapeType.RECTANGLE and self.rect is not None:
            rx, ry, rw, rh = self.rect
            x0 = max(0, min(width, int(round(min(rx, rx + rw)))))
            x1 = max(0, min(width, int(round(max(rx, rx + rw)))))
            y0 = max(0, min(height, int(round(min(ry, ry + rh)))))
            y1 = max(0, min(height, int(round(max(ry, ry + rh)))))
            if x1 > x0 and y1 > y0:
                out[y0:y1, x0:x1] = True
            return out

        if self.shape_type == RoiShapeType.POLYGON and len(self.polygon) >= 3:
            pts = np.round(np.asarray(self.polygon, dtype=np.float64)).astype(np.int32)
            canvas = np.zeros((height, width), dtype=np.uint8)
            cv2.fillPoly(canvas, [pts.reshape((-1, 1, 2))], 1)
            return canvas.astype(bool)

        if self.shape_type == RoiShapeType.MASK and self.mask is not None and self.mask.ndim == 2:
            m = np.asarray(self.mask, dtype=bool)
            ox, oy = self.mask_offset
            mh, mw = m.shape
            src_x0 = max(0, -ox)
            src_y0 = max(0, -oy)
            dst_x0 = max(0, ox)
            dst_y0 = max(0, oy)
            copy_w = min(mw - src_x0, width - dst_x0)
            copy_h = min(mh - src_y0, height - dst_y0)
            if copy_w > 0 and copy_h > 0:
                out[dst_y0 : dst_y0 + copy_h, dst_x0 : dst_x0 + copy_w] = m[
                    src_y0 : src_y0 + copy_h, src_x0 : src_x0 + copy_w
                ]
            return out
        return out

    def to_crop_mask(self, crop_bbox: tuple[int, int, int, int], img_w: int, img_h: int) -> np.ndarray:
        """Merasterisasi ROI secara hemat memori langsung pada bounding crop ``(x0, y0, x1, y1)``."""
        cx0, cy0, cx1, cy1 = crop_bbox
        cw = max(0, cx1 - cx0)
        ch = max(0, cy1 - cy0)
        if cw <= 0 or ch <= 0:
            return np.zeros((0, 0), dtype=bool)

        if self.shape_type == RoiShapeType.RECTANGLE and self.rect is not None:
            rx, ry, rw, rh = self.rect
            x0 = max(0, min(cw, int(round(min(rx, rx + rw))) - cx0))
            x1 = max(0, min(cw, int(round(max(rx, rx + rw))) - cx0))
            y0 = max(0, min(ch, int(round(min(ry, ry + rh))) - cy0))
            y1 = max(0, min(ch, int(round(max(ry, ry + rh))) - cy0))
            out = np.zeros((ch, cw), dtype=bool)
            if x1 > x0 and y1 > y0:
                out[y0:y1, x0:x1] = True
            return out

        if self.shape_type == RoiShapeType.POLYGON and len(self.polygon) >= 3:
            pts = np.asarray(self.polygon, dtype=np.float64) - np.array([cx0, cy0], dtype=np.float64)
            pts_i = np.round(pts).astype(np.int32)
            canvas = np.zeros((ch, cw), dtype=np.uint8)
            cv2.fillPoly(canvas, [pts_i.reshape((-1, 1, 2))], 1)
            return canvas.astype(bool)

        full_m = self.to_mask(img_h, img_w)
        return full_m[cy0:cy1, cx0:cx1].copy()

    def geometry_signature(self) -> str:
        """Tanda tangan ringkas geometri ROI untuk kunci cache deterministik."""
        if self.shape_type == RoiShapeType.RECTANGLE and self.rect is not None:
            return f"{self.region_id}:RECT:{tuple(round(float(v), 2) for v in self.rect)}"
        if self.shape_type == RoiShapeType.POLYGON:
            pts = tuple((round(float(x), 2), round(float(y), 2)) for x, y in self.polygon)
            return f"{self.region_id}:POLY:{len(pts)}:{hash(pts)}"
        if self.shape_type == RoiShapeType.MASK and self.mask is not None:
            nz = int(np.count_nonzero(self.mask))
            return f"{self.region_id}:MASK:{self.mask.shape}:{self.mask_offset}:{nz}:{hash(self.mask.tobytes())}"
        return f"{self.region_id}:EMPTY"

    def to_dict(self) -> dict[str, Any]:
        """Serialisasi ROI ke dictionary JSON yang reproducible."""
        d: dict[str, Any] = {
            "region_id": self.region_id,
            "kind": self.kind.value,
            "shape_type": self.shape_type.value,
            "label": self.label or self.region_id,
            "enabled": self.enabled,
        }
        if self.rect is not None:
            d["rect"] = [round(float(v), 3) for v in self.rect]
        if self.polygon:
            d["polygon"] = [[round(float(x), 3), round(float(y), 3)] for x, y in self.polygon]
        if self.mask is not None:
            d["mask_shape"] = list(self.mask.shape)
            d["mask_offset"] = list(self.mask_offset)
            d["mask_pixel_count"] = int(np.count_nonzero(self.mask))
        return d

    def transformed(self, op: str, old_w: int, old_h: int) -> "RoiRegion":
        """Mentransformasikan ROI mengikuti operasi geometri viewer (``cw``, ``ccw``, ``flip_h``, ``flip_v``)."""
        def _pt(x: float, y: float) -> tuple[float, float]:
            if op == "cw":
                return (float(old_h) - y, x)
            if op == "ccw":
                return (y, float(old_w) - x)
            if op == "flip_h":
                return (float(old_w) - x, y)
            if op == "flip_v":
                return (x, float(old_h) - y)
            return (x, y)

        if self.shape_type == RoiShapeType.RECTANGLE and self.rect is not None:
            rx, ry, rw, rh = self.rect
            corners = [_pt(rx, ry), _pt(rx + rw, ry), _pt(rx + rw, ry + rh), _pt(rx, ry + rh)]
            xs = [c[0] for c in corners]
            ys = [c[1] for c in corners]
            return RoiRegion(
                region_id=self.region_id,
                kind=self.kind,
                shape_type=self.shape_type,
                rect=(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)),
                label=self.label,
                enabled=self.enabled,
            )
        if self.shape_type == RoiShapeType.POLYGON and self.polygon:
            new_poly = tuple(_pt(x, y) for x, y in self.polygon)
            return RoiRegion(
                region_id=self.region_id,
                kind=self.kind,
                shape_type=self.shape_type,
                polygon=new_poly,
                label=self.label,
                enabled=self.enabled,
            )
        if self.shape_type == RoiShapeType.MASK and self.mask is not None:
            full = self.to_mask(old_h, old_w)
            if op == "cw":
                new_m = np.ascontiguousarray(np.rot90(full, k=-1))
            elif op == "ccw":
                new_m = np.ascontiguousarray(np.rot90(full, k=1))
            elif op == "flip_h":
                new_m = np.ascontiguousarray(np.fliplr(full))
            elif op == "flip_v":
                new_m = np.ascontiguousarray(np.flipud(full))
            else:
                new_m = full
            return RoiRegion(
                region_id=self.region_id,
                kind=self.kind,
                shape_type=RoiShapeType.MASK,
                mask=new_m,
                mask_offset=(0, 0),
                label=self.label,
                enabled=self.enabled,
            )
        return self


@dataclass
class QuantitativeRoiSet:
    """Kumpulan Signal ROI dan satu atau lebih Background ROI beserta riwayat Undo/Redo."""

    signal_roi: RoiRegion | None = None
    background_rois: list[RoiRegion] = field(default_factory=list)
    _undo_stack: list[tuple[RoiRegion | None, list[RoiRegion]]] = field(default_factory=list, repr=False)
    _redo_stack: list[tuple[RoiRegion | None, list[RoiRegion]]] = field(default_factory=list, repr=False)

    def _snapshot(self) -> None:
        self._undo_stack.append((self.signal_roi, list(self.background_rois)))
        if len(self._undo_stack) > 40:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def set_signal_roi(self, roi: RoiRegion | None) -> None:
        self._snapshot()
        self.signal_roi = roi

    def add_background_roi(self, roi: RoiRegion) -> RoiRegion:
        self._snapshot()
        if not roi.region_id:
            roi = RoiRegion(
                region_id=self.next_background_id(),
                kind=RoiKind.BACKGROUND,
                shape_type=roi.shape_type,
                rect=roi.rect,
                polygon=roi.polygon,
                mask=roi.mask,
                mask_offset=roi.mask_offset,
                label=roi.label or self.next_background_id(),
                enabled=roi.enabled,
            )
        self.background_rois.append(roi)
        return roi

    def remove_region(self, region_id: str) -> bool:
        if self.signal_roi is not None and self.signal_roi.region_id == region_id:
            self._snapshot()
            self.signal_roi = None
            return True
        for idx, bg in enumerate(self.background_rois):
            if bg.region_id == region_id:
                self._snapshot()
                self.background_rois.pop(idx)
                return True
        return False

    def reset(self) -> None:
        if self.signal_roi is not None or self.background_rois:
            self._snapshot()
        self.signal_roi = None
        self.background_rois.clear()

    def undo(self) -> bool:
        if not self._undo_stack:
            return False
        self._redo_stack.append((self.signal_roi, list(self.background_rois)))
        sig, bgs = self._undo_stack.pop()
        self.signal_roi = sig
        self.background_rois = bgs
        return True

    def redo(self) -> bool:
        if not self._redo_stack:
            return False
        self._undo_stack.append((self.signal_roi, list(self.background_rois)))
        sig, bgs = self._redo_stack.pop()
        self.signal_roi = sig
        self.background_rois = bgs
        return True

    def next_background_id(self) -> str:
        used = {bg.region_id for bg in self.background_rois}
        n = 1
        while f"B{n}" in used:
            n += 1
        return f"B{n}"

    def active_background_rois(self) -> tuple[RoiRegion, ...]:
        return tuple(bg for bg in self.background_rois if bg.enabled)

    def signature(self) -> str:
        sig_s = self.signal_roi.geometry_signature() if self.signal_roi is not None else "NONE"
        bgs_s = "|".join(bg.geometry_signature() for bg in self.active_background_rois())
        return f"S={sig_s};BG=[{bgs_s}]"

    def to_dict(self) -> dict[str, Any]:
        return {
            "signal_roi": self.signal_roi.to_dict() if self.signal_roi is not None else None,
            "background_rois": [bg.to_dict() for bg in self.background_rois],
        }


def detect_roi_overlap(
    signal_roi: RoiRegion | None,
    background_rois: list[RoiRegion] | tuple[RoiRegion, ...],
    *,
    width: int,
    height: int,
) -> tuple[np.ndarray, tuple[str, ...]]:
    """Mendeteksi piksel overlap antara Signal ROI dan seluruh Background ROI.

    Mengembalikan ``(overlap_mask_bool, overlapping_bg_region_ids)``.
    """
    overlap_mask = np.zeros((height, width), dtype=bool)
    if signal_roi is None or not background_rois or width <= 0 or height <= 0:
        return overlap_mask, ()

    sig_mask = signal_roi.to_mask(height, width)
    if not np.any(sig_mask):
        return overlap_mask, ()

    overlapping_ids: list[str] = []
    for bg in background_rois:
        if not bg.enabled:
            continue
        bg_mask = bg.to_mask(height, width)
        inter = sig_mask & bg_mask
        if np.any(inter):
            overlap_mask |= inter
            overlapping_ids.append(bg.region_id)

    return overlap_mask, tuple(overlapping_ids)
