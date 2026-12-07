"""Modul penggabungan hasil Multi-View TTA (Test-Time Augmentation) untuk AHD HILALONE.

Prinsip ilmiah ketat:
  * Pemetaan balik koordinat menggunakan transformasi invers terhadap ke-4 sudut kotak,
    lalu membentuk ulang xyxy dan clipping ke batas dimensi sumber asli.
  * Penggabungan kandidat antar-variasi menggunakan class-aware NMS.
  * Confidence asli dari YOLO TIDAK PERNAH dimodifikasi (tidak dirata-rata, tidak dikali,
    dan tidak diberi bonus berdasarkan jumlah variasi pendukung).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from hilalone.ahd.models import (
    AHD_MAX_DIAGNOSTIC_CANDIDATES,
    AhdDetectionBox,
    AhdViewAuditRecord,
)


def inverse_transform_box_corners(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    *,
    orientation_deg: int,
    orig_w: int,
    orig_h: int,
) -> tuple[float, float, float, float]:
    """Memetakan 4 sudut kotak dari ruang citra terotasi kembali ke koordinat sumber asli.

    Konvensi rotasi maju (sesuai ``cv2.rotate``):
      * ``0``   : identitas, ukuran ``(orig_w, orig_h)``.
      * ``90``  : 90° searah jarum jam (CW), ukuran ``(orig_h, orig_w)``,
                  ``(x', y') = (orig_h - y, x)`` -> invers ``(x, y) = (y', orig_h - x')``.
      * ``180`` : 180°, ukuran ``(orig_w, orig_h)``,
                  ``(x', y') = (orig_w - x, orig_h - y)`` -> invers ``(x, y) = (orig_w - x', orig_h - y')``.
      * ``270`` : 90° berlawanan jarum jam (CCW / 270° CW), ukuran ``(orig_h, orig_w)``,
                  ``(x', y') = (y, orig_w - x)`` -> invers ``(x, y) = (orig_w - y', x')``.
    """
    deg = int(orientation_deg) % 360
    corners = (
        (float(x1), float(y1)),
        (float(x2), float(y1)),
        (float(x2), float(y2)),
        (float(x1), float(y2)),
    )
    ow = float(orig_w)
    oh = float(orig_h)

    mapped_x: list[float] = []
    mapped_y: list[float] = []
    for rx, ry in corners:
        if deg == 90:
            ox, oy = ry, oh - rx
        elif deg == 180:
            ox, oy = ow - rx, oh - ry
        elif deg == 270:
            ox, oy = ow - ry, rx
        else:
            ox, oy = rx, ry
        mapped_x.append(ox)
        mapped_y.append(oy)

    fx1 = max(0.0, min(ow, min(mapped_x)))
    fy1 = max(0.0, min(oh, min(mapped_y)))
    fx2 = max(0.0, min(ow, max(mapped_x)))
    fy2 = max(0.0, min(oh, max(mapped_y)))
    return (fx1, fy1, fx2, fy2)


def compute_box_iou(a: AhdDetectionBox, b: AhdDetectionBox) -> float:
    """Menghitung Intersection over Union (IoU) antara dua bounding box dalam ruang piksel asli."""
    ix1 = max(a.x1, b.x1)
    iy1 = max(a.y1, b.y1)
    ix2 = min(a.x2, b.x2)
    iy2 = min(a.y2, b.y2)
    iw = max(0.0, ix2 - ix1)
    ih = max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0.0:
        return 0.0
    area_a = max(0.0, a.x2 - a.x1) * max(0.0, a.y2 - a.y1)
    area_b = max(0.0, b.x2 - b.x1) * max(0.0, b.y2 - b.y1)
    denom = area_a + area_b - inter
    return float(inter / denom) if denom > 0.0 else 0.0


@dataclass(frozen=True)
class TtaFusionOutput:
    """Hasil penggabungan kandidat dari seluruh variasi view tanpa mengubah skor raw YOLO."""

    display_boxes: tuple[AhdDetectionBox, ...]
    diagnostic_boxes: tuple[AhdDetectionBox, ...]
    max_raw_confidence: float | None
    nms_suppressed_count: int
    best_orientation_deg: int | None
    best_imgsz: int | None
    best_color_variant: str | None
    diagnostic_status: str  # "DETECTED", "REJECTED_BY_THRESHOLD", "NO_CANDIDATE"


def fuse_tta_candidates(
    view_records: Sequence[AhdViewAuditRecord],
    *,
    iou_threshold: float = 0.45,
    display_conf: float = 0.294,
    max_diagnostic: int = AHD_MAX_DIAGNOSTIC_CANDIDATES,
) -> TtaFusionOutput:
    """Menggabungkan kandidat multi-view dengan class-aware NMS sambil menjaga confidence asli YOLO."""
    raw_pool: list[tuple[AhdDetectionBox, AhdViewAuditRecord]] = []
    for rec in view_records:
        for box in rec.boxes:
            raw_pool.append((box, rec))

    if not raw_pool:
        return TtaFusionOutput(
            display_boxes=(),
            diagnostic_boxes=(),
            max_raw_confidence=None,
            nms_suppressed_count=0,
            best_orientation_deg=None,
            best_imgsz=None,
            best_color_variant=None,
            diagnostic_status="NO_CANDIDATE",
        )

    # Urutkan ketat berdasarkan raw confidence YOLO tertinggi (tidak ada pengubahan skor)
    raw_pool.sort(key=lambda pair: pair[0].confidence, reverse=True)

    kept: list[AhdDetectionBox] = []
    suppressed = 0
    used = [False] * len(raw_pool)

    for i, (rep_box, rep_rec) in enumerate(raw_pool):
        if used[i]:
            continue
        used[i] = True
        supporting_views: list[str] = [rep_rec.view_id]
        merged_ious: list[float] = []

        for j in range(i + 1, len(raw_pool)):
            if used[j]:
                continue
            cand_box, cand_rec = raw_pool[j]
            if cand_box.class_id != rep_box.class_id:
                continue
            ov_iou = compute_box_iou(rep_box, cand_box)
            if ov_iou >= float(iou_threshold):
                used[j] = True
                suppressed += 1
                merged_ious.append(ov_iou)
                if cand_rec.view_id not in supporting_views:
                    supporting_views.append(cand_rec.view_id)

        eff_fusion_iou = (
            round(float(sum(merged_ious) / len(merged_ious)), 4)
            if merged_ious
            else (rep_box.fusion_iou if rep_box.fusion_iou is not None else 1.0)
        )
        fused_box = AhdDetectionBox(
            x1=rep_box.x1,
            y1=rep_box.y1,
            x2=rep_box.x2,
            y2=rep_box.y2,
            class_id=rep_box.class_id,
            label=rep_box.label,
            confidence=rep_box.confidence,  # Raw confidence YOLO dipertahankan utuh!
            support_count=len(supporting_views),
            best_orientation_deg=rep_rec.orientation_deg,
            best_imgsz=rep_rec.imgsz,
            best_color_variant=rep_rec.color_variant,
            supporting_views=tuple(supporting_views),
            raw_model_xyxy=rep_box.raw_model_xyxy,
            rotated_xyxy=rep_box.rotated_xyxy,
            was_clipped=rep_box.was_clipped,
            source_dimensions=rep_box.source_dimensions,
            fusion_iou=eff_fusion_iou,
        )
        kept.append(fused_box)
        if len(kept) >= int(max_diagnostic):
            # Hitung sisa kandidat yang tidak ikut disimpan sebagai suppressed
            remaining_unused = sum(1 for k in range(i + 1, len(raw_pool)) if not used[k])
            suppressed += remaining_unused
            break

    diagnostic_boxes = tuple(kept)
    display_boxes = tuple(b for b in diagnostic_boxes if b.confidence >= float(display_conf))
    best = diagnostic_boxes[0]
    status = "DETECTED" if display_boxes else "REJECTED_BY_THRESHOLD"

    return TtaFusionOutput(
        display_boxes=display_boxes,
        diagnostic_boxes=diagnostic_boxes,
        max_raw_confidence=best.confidence,
        nms_suppressed_count=suppressed,
        best_orientation_deg=best.best_orientation_deg,
        best_imgsz=best.best_imgsz,
        best_color_variant=best.best_color_variant,
        diagnostic_status=status,
    )
