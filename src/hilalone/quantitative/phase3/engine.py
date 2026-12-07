"""Orkestrator Phase 3 — Geometrical & Curvature Characterization Engine."""

from __future__ import annotations

import time
from typing import Mapping, Sequence

import numpy as np

from hilalone.quantitative.phase2.centerline import extract_centerline
from hilalone.quantitative.phase2.models import Phase2Result
from hilalone.quantitative.phase3.arc_geometry import compute_arc_geometry
from hilalone.quantitative.phase3.centerline_prep import prepare_centerline
from hilalone.quantitative.phase3.circle_fitting import fit_circular_arc
from hilalone.quantitative.phase3.curvature import compute_curvature_analysis, compute_endpoint_tangents
from hilalone.quantitative.phase3.ellipse_fitting import fit_ellipse_and_compare
from hilalone.quantitative.phase3.models import (
    Phase3Config,
    Phase3Result,
    Phase3SensitivityRange,
)


def _compute_sensitivity_range(
    sensitivity_masks: Mapping[str, np.ndarray],
    config: Phase3Config,
    *,
    min_spur_length_px: float = 4.0,
) -> Phase3SensitivityRange | None:
    """Menjalankan propagasi ketidakpastian sudut busur & radius pada varian mask segmentasi Phase 2.

    Menggunakan perturbasi batas/threshold segmentasi yang nyata (BUKAN naive i.i.d. point bootstrap).
    """
    if not sensitivity_masks:
        return None
    angles: dict[str, float] = {}
    radii: dict[str, float] = {}
    for name, mask in sensitivity_masks.items():
        if mask is None or int(np.count_nonzero(mask)) < 5:
            continue
        cl = extract_centerline(
            mask,
            min_spur_length_px=min_spur_length_px,
            calibration=config.calibration,
        )
        if len(cl.points_xy) < 5:
            continue
        prep = prepare_centerline(cl.points_xy, config)
        cfit = fit_circular_arc(prep, config)
        if not cfit.success or cfit.radius is None:
            continue
        arc = compute_arc_geometry(prep, cfit, config)
        if arc.central_angle_deg is not None:
            angles[name] = float(arc.central_angle_deg)
            radii[name] = float(cfit.radius)

    if not angles:
        return None
    a_vals = list(angles.values())
    r_vals = list(radii.values())
    a_min, a_max = min(a_vals), max(a_vals)
    r_min, r_max = min(r_vals), max(r_vals)
    return Phase3SensitivityRange(
        label="Segmentation Sensitivity Range",
        variant_angles_deg=angles,
        variant_radii=radii,
        angle_min_deg=float(a_min),
        angle_max_deg=float(a_max),
        angle_span_deg=float(a_max - a_min),
        radius_min=float(r_min),
        radius_max=float(r_max),
        straddles_180_deg=(a_min < 180.0 < a_max),
    )


def run_phase3_analysis(
    centerline_points_xy: Sequence[tuple[float, float]],
    *,
    config: Phase3Config | None = None,
    filename: str = "citra_aktif",
    sensitivity_masks: Mapping[str, np.ndarray] | None = None,
    min_spur_length_px: float = 4.0,
) -> Phase3Result:
    """Menjalankan Phase 3 — Geometrical & Curvature Characterization dari centerline terurut."""
    t0 = time.perf_counter()
    cfg = config or Phase3Config()

    # 1. Persiapan centerline (raw & smoothed terpisah, koordinat Kartesian kerja)
    prepared = prepare_centerline(centerline_points_xy, cfg)
    warnings: list[str] = list(prepared.warnings)

    # 2. Circular Arc Fitting (Taubin/Kåsa + nonlinear least squares)
    cfit = fit_circular_arc(prepared, cfg)
    warnings.extend(cfit.warnings)

    # 3. Propagasi rentang sensitivitas segmentasi (jika varian mask Phase 2 tersedia)
    sens_range: Phase3SensitivityRange | None = None
    if cfg.run_sensitivity_propagation and sensitivity_masks:
        sens_range = _compute_sensitivity_range(
            sensitivity_masks,
            cfg,
            min_spur_length_px=min_spur_length_px,
        )

    # 4. Geometri busur & klasifikasi 180° (dengan angle unwrapping centerline terurut)
    arc = compute_arc_geometry(prepared, cfit, cfg, sensitivity_range=sens_range)
    warnings.extend(arc.warnings)

    # 5. Kelengkungan lokal κ(s) & tangen ujung
    curv = compute_curvature_analysis(prepared, cfit, cfg)
    warnings.extend(curv.warnings)
    tang = compute_endpoint_tangents(prepared, cfg)

    # 6. Ellipse fitting & perbandingan model
    efit = fit_ellipse_and_compare(
        prepared,
        cfit,
        cfg,
        central_angle_deg=arc.central_angle_deg,
    )
    warnings.extend(efit.warnings)

    return Phase3Result(
        filename=filename,
        unit_label=cfg.calibration.unit_label,
        config=cfg,
        prepared=prepared,
        circle_fit=cfit,
        arc_geometry=arc,
        curvature=curv,
        tangents=tang,
        ellipse_fit=efit,
        sensitivity_range=sens_range,
        warnings=tuple(dict.fromkeys(warnings)),
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )


def run_phase3_from_phase2(
    phase2_result: Phase2Result,
    *,
    config: Phase3Config | None = None,
) -> Phase3Result:
    """Helper integrasi langsung dari hasil Phase 2 (mewarisi centerline, kalibrasi, & varian sensitivitas)."""
    pts = phase2_result.centerline.points_xy if phase2_result.centerline else ()
    cfg = config
    if cfg is None:
        cfg = Phase3Config(calibration=phase2_result.config.calibration)
    return run_phase3_analysis(
        pts,
        config=cfg,
        filename=phase2_result.filename,
        sensitivity_masks=phase2_result.sensitivity_masks,
        min_spur_length_px=phase2_result.config.min_spur_length_px,
    )
