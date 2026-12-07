"""Ekspor hasil Phase 2 — Crescent Morphometry (CSV, JSON, Mask PNG, Overlay PNG, Centerline PNG, Thickness CSV)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import cv2
import numpy as np

from hilalone.quantitative.phase2.models import Phase2Result


def export_morphometry_json(result: Phase2Result, path: str | Path) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def export_morphometry_csv(result: Phase2Result, path: str | Path) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    unit = result.config.calibration.unit_label
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["section", "metric", "value_px", "value_calibrated", "unit"])
        if result.dimensions:
            d = result.dimensions
            w.writerow(["area", "Mask Area", d.mask_area_px, f"{d.mask_area_cal:.6g}", f"{unit}^2"])
            w.writerow(["area", "Contour Area", f"{d.contour_area_px:.4f}", f"{d.contour_area_cal:.6g}", f"{unit}^2"])
            w.writerow(["dimension", "BBox Width", d.bbox_width_px, f"{d.bbox_width_cal:.6g}", unit])
            w.writerow(["dimension", "BBox Height", d.bbox_height_px, f"{d.bbox_height_cal:.6g}", unit])
            w.writerow(["dimension", "Max Feret Diameter", d.max_feret_px, d.max_feret_cal, unit])
            w.writerow(["dimension", "Min Feret Diameter", d.min_feret_px, d.min_feret_cal, unit])
            w.writerow(["dimension", "Perimeter", d.perimeter_px, d.perimeter_cal, unit])
            w.writerow(["morphology", "Major Axis", d.major_axis_length_px, "", "px"])
            w.writerow(["morphology", "Minor Axis", d.minor_axis_length_px, "", "px"])
            w.writerow(["morphology", "Aspect Ratio", d.aspect_ratio, "", "ratio"])
            w.writerow(["morphology", "Solidity", d.solidity, "", "ratio"])
            w.writerow(["morphology", "Extent", d.extent, "", "ratio"])
            w.writerow(["morphology", "Eccentricity", d.eccentricity, "", "ratio"])
        if result.centerline:
            c = result.centerline
            w.writerow(["centerline", "Path Length", c.path_length_px, c.path_length_cal, unit])
            w.writerow(["centerline", "Chord Length", c.chord_length_px, c.chord_length_cal, unit])
        if result.thickness:
            t = result.thickness
            w.writerow(["thickness_full", "Cross-Section Max", t.cross_section_full_px.max_val, t.cross_section_full_cal.max_val, unit])
            w.writerow(["thickness_full", "Cross-Section Mean", t.cross_section_full_px.mean_val, t.cross_section_full_cal.mean_val, unit])
            w.writerow(["thickness_full", "Cross-Section Median", t.cross_section_full_px.median_val, t.cross_section_full_cal.median_val, unit])
            w.writerow(["thickness_interior", "Cross-Section Mean (Interior)", t.cross_section_interior_px.mean_val, t.cross_section_interior_cal.mean_val, unit])
            w.writerow(["thickness_interior", "Cross-Section Median (Interior)", t.cross_section_interior_px.median_val, t.cross_section_interior_cal.median_val, unit])
            w.writerow(["thickness_interior", "Cross-Section Min (Interior)", t.cross_section_interior_px.min_val, t.cross_section_interior_cal.min_val, unit])
            w.writerow(["thickness_edt", "EDT Medial-Axis Max", t.edt_full_px.max_val, "", "px"])
            w.writerow(["thickness_edt", "EDT Medial-Axis Mean (Interior)", t.edt_interior_px.mean_val, "", "px"])
    return out


def export_thickness_profile_csv(result: Phase2Result, path: str | Path) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "sample_index",
            "arc_position_px",
            "arc_fraction",
            "center_x",
            "center_y",
            "cross_section_width_px",
            "cross_section_width_cal",
            "edt_width_px",
            "edt_width_cal",
            "is_interior",
            "valid",
            "invalid_reason",
        ])
        if result.thickness:
            for s in result.thickness.samples:
                w.writerow([
                    s.sample_index,
                    f"{s.arc_position_px:.4f}",
                    f"{s.arc_fraction:.5f}",
                    f"{s.center_xy[0]:.3f}",
                    f"{s.center_xy[1]:.3f}",
                    "" if s.cross_section_width_px is None else f"{s.cross_section_width_px:.4f}",
                    "" if s.cross_section_width_cal is None else f"{s.cross_section_width_cal:.6g}",
                    "" if s.edt_width_px is None else f"{s.edt_width_px:.4f}",
                    "" if s.edt_width_cal is None else f"{s.edt_width_cal:.6g}",
                    s.is_interior,
                    s.valid,
                    s.invalid_reason,
                ])
    return out


def export_mask_png(result: Phase2Result, path: str | Path) -> Path:
    """Menyimpan mask biner komponen utama (0/255) sebagai PNG lossless."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    u8 = result.primary_mask.astype(np.uint8) * 255
    ok, buf = cv2.imencode(".png", u8)
    if not ok:
        raise RuntimeError("Gagal menyandikan mask PNG.")
    out.write_bytes(buf.tobytes())
    return out


def _to_bgr_u8(image_data: np.ndarray) -> np.ndarray:
    arr = np.asarray(image_data)
    if arr.dtype == np.uint8:
        vis = arr.copy()
    else:
        f = arr.astype(np.float64)
        finite = np.isfinite(f)
        if np.any(finite):
            lo, hi = float(np.percentile(f[finite], 1.0)), float(np.percentile(f[finite], 99.5))
            if hi <= lo:
                hi = lo + 1.0
            norm = np.clip((f - lo) / (hi - lo), 0.0, 1.0)
        else:
            norm = np.zeros_like(f)
        vis = np.round(norm * 255.0).astype(np.uint8)
    if vis.ndim == 2:
        return cv2.cvtColor(vis, cv2.COLOR_GRAY2BGR)
    if vis.shape[2] >= 3:
        return cv2.cvtColor(vis[:, :, :3], cv2.COLOR_RGB2BGR)
    return cv2.cvtColor(vis[:, :, 0], cv2.COLOR_GRAY2BGR)


def export_morphometry_overlay_png(
    result: Phase2Result,
    base_image: np.ndarray,
    path: str | Path,
    *,
    draw_cross_sections: bool = True,
) -> Path:
    """Menyimpan pratinjau overlay morfometri (mask tint, kontur, centerline, irisan ketebalan, endpoint)."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    bgr = _to_bgr_u8(base_image)

    # Mask semi-transparan cyan
    if result.primary_mask.shape[:2] == bgr.shape[:2]:
        overlay = bgr.copy()
        overlay[result.primary_mask] = (230, 210, 40)  # BGR cyan-ish
        bgr = cv2.addWeighted(bgr, 0.75, overlay, 0.25, 0)

    # Kontur
    for cnt in result.contours_xy:
        if len(cnt) >= 2:
            pts = np.round(np.asarray(cnt, dtype=np.float64)).astype(np.int32).reshape((-1, 1, 2))
            cv2.polylines(bgr, [pts], isClosed=True, color=(0, 255, 255), thickness=1, lineType=cv2.LINE_AA)

    # Irisan ketebalan tegak lurus
    if draw_cross_sections and result.thickness:
        for s in result.thickness.samples:
            if s.valid and s.p_pos_xy and s.p_neg_xy:
                p1 = (int(round(s.p_pos_xy[0])), int(round(s.p_pos_xy[1])))
                p2 = (int(round(s.p_neg_xy[0])), int(round(s.p_neg_xy[1])))
                cv2.line(bgr, p1, p2, (255, 160, 40), 1, cv2.LINE_AA)

    # Centerline & endpoints
    if result.centerline and len(result.centerline.points_xy) >= 2:
        pts = np.round(np.asarray(result.centerline.points_xy, dtype=np.float64)).astype(np.int32).reshape((-1, 1, 2))
        cv2.polylines(bgr, [pts], isClosed=False, color=(60, 90, 255), thickness=2, lineType=cv2.LINE_AA)
        if result.centerline.endpoint_a:
            p = (int(round(result.centerline.endpoint_a[0])), int(round(result.centerline.endpoint_a[1])))
            cv2.circle(bgr, p, 4, (0, 255, 120), -1, cv2.LINE_AA)
        if result.centerline.endpoint_b:
            p = (int(round(result.centerline.endpoint_b[0])), int(round(result.centerline.endpoint_b[1])))
            cv2.circle(bgr, p, 4, (0, 140, 255), -1, cv2.LINE_AA)

    if result.dimensions and result.dimensions.centroid_xy:
        c = (int(round(result.dimensions.centroid_xy[0])), int(round(result.dimensions.centroid_xy[1])))
        cv2.drawMarker(bgr, c, (255, 255, 255), cv2.MARKER_CROSS, 10, 1, cv2.LINE_AA)

    ok, buf = cv2.imencode(".png", bgr)
    if not ok:
        raise RuntimeError("Gagal menyandikan overlay morfometri PNG.")
    out.write_bytes(buf.tobytes())
    return out
