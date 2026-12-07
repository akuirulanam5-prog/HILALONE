"""Ekspor hasil Phase 3 — Geometrical Characterization (CSV, JSON, Curvature CSV, Residuals CSV, PNG, SVG)."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import cv2
import numpy as np

from hilalone.quantitative.phase2.export import _to_bgr_u8
from hilalone.quantitative.phase3.models import Phase3Result


def export_geometry_json(result: Phase3Result, path: str | Path) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def export_geometry_csv(result: Phase3Result, path: str | Path) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    u = result.unit_label
    cf = result.circle_fit
    ag = result.arc_geometry
    cv_res = result.curvature
    ef = result.ellipse_fit
    tg = result.tangents

    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["section", "metric", "value", "unit", "notes"])
        w.writerow(["circle_fit", "Fit Quality", cf.fit_quality.value, "", f"loss={cf.loss_used.value}, init={cf.init_method}"])
        w.writerow(["circle_fit", "Radius", cf.radius, u, ""])
        w.writerow(["circle_fit", "Global Curvature (1/R)", cf.global_curvature, f"1/{u}", ""])
        w.writerow(["circle_fit", "RMSE", cf.rmse, u, ""])
        w.writerow(["circle_fit", "Median Abs Residual", cf.median_abs_residual, u, ""])
        w.writerow(["circle_fit", "P95 Abs Residual", cf.p95_abs_residual, u, ""])
        w.writerow(["circle_fit", "Max Abs Residual", cf.max_abs_residual, u, ""])
        w.writerow(["circle_fit", "NRMSE (RMSE/Chord)", cf.nrmse_chord, "ratio", ""])

        w.writerow(["arc_geometry", "Central Angle (Image-Plane)", ag.central_angle_deg, "deg", ag.disclaimer])
        w.writerow(["arc_geometry", "Half-Circle Classification", ag.half_circle_class.value, "", ag.half_circle_reason])
        w.writerow(["arc_geometry", "Half-Circle Fraction (theta/180)", ag.half_circle_fraction, "ratio", ""])
        w.writerow(["arc_geometry", "Delta from 180 deg", ag.delta_from_180_deg, "deg", ""])
        w.writerow(["arc_geometry", "Arc Length (Fitted R*theta)", ag.arc_length_fitted, u, ""])
        w.writerow(["arc_geometry", "Arc Length (Centerline Measured)", ag.arc_length_measured, u, ""])
        w.writerow(["arc_geometry", "Chord Length (Measured)", ag.chord_measured, u, ""])
        w.writerow(["arc_geometry", "Chord Length (Theoretical 2R sin(theta/2))", ag.chord_theoretical, u, ""])
        w.writerow(["arc_geometry", "Chord Consistency Error", ag.chord_consistency_error_pct, "%", ""])
        w.writerow(["arc_geometry", "Sagitta (Fitted)", ag.sagitta_fitted, u, ""])
        w.writerow(["arc_geometry", "Sagitta (Measured)", ag.sagitta_measured, u, ""])
        w.writerow(["arc_geometry", "Ratio Q = L / c", ag.ratio_q_arc_to_chord, "ratio", "180 deg = pi/2 (1.5708)"])
        w.writerow(["arc_geometry", "Ratio S = s / c", ag.ratio_s_sagitta_to_chord, "ratio", "180 deg = 0.5000"])

        w.writerow(["curvature", "Mean |kappa|", cv_res.mean_abs_kappa, f"1/{u}", ""])
        w.writerow(["curvature", "Median |kappa|", cv_res.median_abs_kappa, f"1/{u}", ""])
        w.writerow(["curvature", "Curvature CV", cv_res.curvature_cv, "ratio", ""])
        w.writerow(["curvature", "Median Local Radius", cv_res.median_local_radius, u, ""])
        w.writerow(["curvature", "Integrated Turning Angle", cv_res.integrated_turning_angle_deg, "deg", ""])

        w.writerow(["tangents", "Endpoint Tangent Difference", tg.tangent_direction_diff_deg, "deg", f"window={tg.window_points_used} pts"])
        w.writerow(["ellipse", "Model Suitability", ef.suitability.value, "", ef.recommendation])
        w.writerow(["ellipse", "Ellipse Semi-Major a", ef.semi_major_a, u, ""])
        w.writerow(["ellipse", "Ellipse Semi-Minor b", ef.semi_minor_b, u, ""])
        w.writerow(["ellipse", "Ellipse Eccentricity", ef.eccentricity, "ratio", ""])
        w.writerow(["ellipse", "Ellipse RMSE", ef.rmse, u, ""])
    return out


def export_curvature_profile_csv(result: Phase3Result, path: str | Path) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["index", "arc_s", "arc_fraction", "img_x", "img_y", "signed_kappa", "abs_kappa", "local_radius", "is_nearly_straight"])
        for s in result.curvature.samples:
            w.writerow([
                s.index,
                f"{s.arc_s:.4f}",
                f"{s.arc_fraction:.5f}",
                f"{s.img_xy[0]:.3f}",
                f"{s.img_xy[1]:.3f}",
                f"{s.signed_kappa:.8g}",
                f"{s.abs_kappa:.8g}",
                "" if s.local_radius is None else f"{s.local_radius:.4f}",
                s.is_nearly_straight,
            ])
    return out


def export_residuals_and_angles_csv(result: Phase3Result, path: str | Path) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["index", "arc_s", "img_x", "img_y", "unwrapped_angle_deg", "radial_residual_signed"])
        res = result.circle_fit.residuals_signed
        angs = result.arc_geometry.unwrapped_angles_deg
        pts = result.prepared.smoothed_img_xy
        arcs = result.prepared.arc_s
        n = min(len(pts), len(arcs))
        for i in range(n):
            w.writerow([
                i,
                f"{arcs[i]:.4f}",
                f"{pts[i][0]:.3f}",
                f"{pts[i][1]:.3f}",
                "" if i >= len(angs) else f"{angs[i]:.4f}",
                "" if i >= len(res) else f"{res[i]:.6g}",
            ])
    return out


def export_geometry_overlay_png(
    result: Phase3Result,
    base_image: np.ndarray,
    path: str | Path,
) -> Path:
    """Menyimpan overlay geometri Phase 3 (fitted circle, 180° reference, chord, sagitta, centerline)."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    bgr = _to_bgr_u8(base_image)
    h, w = bgr.shape[:2]

    cf = result.circle_fit
    pts = result.prepared.smoothed_img_xy
    if cf.success and cf.center_img_xy and cf.radius_px:
        cx, cy = cf.center_img_xy
        r_px = float(cf.radius_px)
        # Gambar busur lingkaran fitted (sampled polyline agar aman saat radius sangat besar)
        thetas = np.linspace(0.0, 2.0 * math.pi, 360)
        c_pts = np.column_stack([cx + r_px * np.cos(thetas), cy + r_px * np.sin(thetas)])
        in_view = (c_pts[:, 0] >= -w) & (c_pts[:, 0] <= 2 * w) & (c_pts[:, 1] >= -h) & (c_pts[:, 1] <= 2 * h)
        if np.any(in_view):
            ip = np.round(c_pts).astype(np.int32).reshape((-1, 1, 2))
            cv2.polylines(bgr, [ip], isClosed=True, color=(255, 220, 60), thickness=1, lineType=cv2.LINE_AA)
        # Pusat lingkaran (jika di dalam batas)
        if 0 <= cx < w and 0 <= cy < h:
            cv2.drawMarker(bgr, (int(round(cx)), int(round(cy))), (255, 220, 60), cv2.MARKER_CROSS, 12, 1, cv2.LINE_AA)

    # Chord
    if len(pts) >= 2:
        p0 = (int(round(pts[0][0])), int(round(pts[0][1])))
        p1 = (int(round(pts[-1][0])), int(round(pts[-1][1])))
        cv2.line(bgr, p0, p1, (80, 255, 140), 1, cv2.LINE_AA)
        poly = np.round(np.asarray(pts, dtype=np.float64)).astype(np.int32).reshape((-1, 1, 2))
        cv2.polylines(bgr, [poly], isClosed=False, color=(60, 100, 255), thickness=2, lineType=cv2.LINE_AA)

    ok, buf = cv2.imencode(".png", bgr)
    if not ok:
        raise RuntimeError("Gagal menyandikan overlay geometri PNG.")
    out.write_bytes(buf.tobytes())
    return out


def export_geometry_svg(
    result: Phase3Result,
    path: str | Path,
    *,
    width: int = 800,
    height: int = 600,
) -> Path:
    """Menyimpan diagram vektor SVG (centerline, fitted circle, chord, sagitta, 180° reference) siap publikasi."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    pts = result.prepared.smoothed_img_xy
    cf = result.circle_fit
    ag = result.arc_geometry

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        f'  <rect width="100%" height="100%" fill="#0d1321"/>',
    ]
    if cf.success and cf.center_img_xy and cf.radius_px:
        cx, cy = cf.center_img_xy
        r = cf.radius_px
        lines.append(
            f'  <circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="none" stroke="#38bdf8" stroke-width="1.5" stroke-dasharray="6,4"/>'
        )
        lines.append(
            f'  <circle cx="{cx:.2f}" cy="{cy:.2f}" r="3.5" fill="#38bdf8"/>'
        )
    if len(pts) >= 2:
        p0, p1 = pts[0], pts[-1]
        lines.append(
            f'  <line x1="{p0[0]:.2f}" y1="{p0[1]:.2f}" x2="{p1[0]:.2f}" y2="{p1[1]:.2f}" stroke="#22c55e" stroke-width="1.5" stroke-dasharray="4,3"/>'
        )
        poly_str = " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
        lines.append(
            f'  <polyline points="{poly_str}" fill="none" stroke="#f97316" stroke-width="2.5" stroke-linecap="round"/>'
        )
        lines.append(f'  <circle cx="{p0[0]:.2f}" cy="{p0[1]:.2f}" r="4" fill="#4ade80"/>')
        lines.append(f'  <circle cx="{p1[0]:.2f}" cy="{p1[1]:.2f}" r="4" fill="#fb923c"/>')

    ang_txt = f"{ag.central_angle_deg:.2f} deg" if ag.central_angle_deg is not None else "N/A"
    lines.append(
        f'  <text x="16" y="28" fill="#e2e8f0" font-family="sans-serif" font-size="14">'
        f'HILALONE Phase 3 — Arc Angle: {ang_txt} | Class: {ag.half_circle_class.value} (Image-Plane Arc Geometry)</text>'
    )
    lines.append("</svg>")
    out.write_text("\n".join(lines), encoding="utf-8")
    return out
