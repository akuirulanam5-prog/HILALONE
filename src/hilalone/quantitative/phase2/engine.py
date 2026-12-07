"""Orkestrator Phase 2 — Crescent Morphometry Engine (terintegrasi dengan Phase 1 & Phase 3)."""

from __future__ import annotations

import time
from dataclasses import replace

import cv2
import numpy as np

from hilalone.quantitative.data_source import QuantitativeSourceSnapshot, extract_analysis_plane
from hilalone.quantitative.phase2.centerline import extract_centerline
from hilalone.quantitative.phase2.models import (
    Phase2Config,
    Phase2Result,
    SegmentationMethod,
    SensitivityVariant,
)
from hilalone.quantitative.phase2.morphology import compute_dimensions_and_morphology
from hilalone.quantitative.phase2.segmentation import audit_mask_topology, generate_segmentation_mask
from hilalone.quantitative.phase2.thickness import measure_crescent_thickness


def _pct_delta(new_val: float | None, base_val: float | None) -> float | None:
    if new_val is None or base_val is None or abs(base_val) <= 1e-12:
        return None
    return float(100.0 * (new_val - base_val) / base_val)


def _run_sensitivity_variants(
    *,
    plane: np.ndarray,
    primary_mask: np.ndarray,
    config: Phase2Config,
    working_roi_mask: np.ndarray | None,
    bg_level: float | None,
    bg_sigma: float | None,
    base_area: int,
    base_length: float | None,
    base_max_thick: float | None,
) -> tuple[tuple[SensitivityVariant, ...], dict[str, np.ndarray]]:
    """Menjalankan analisis sensitivitas segmentasi (±1 px boundary & ±threshold)."""
    variants_masks: dict[str, np.ndarray] = {}
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))

    # 1. Perturbasi batas morfologi ±1 piksel (berlaku untuk seluruh metode, termasuk manual)
    u8 = primary_mask.astype(np.uint8)
    eroded = cv2.erode(u8, kernel, iterations=1).astype(bool)
    dilated = cv2.dilate(u8, kernel, iterations=1).astype(bool)
    if np.count_nonzero(eroded) >= 3:
        variants_masks["erode_1px"] = eroded
    if np.count_nonzero(dilated) >= 3:
        variants_masks["dilate_1px"] = dilated

    # 2. Perturbasi ambang ±delta jika menggunakan metode berbasis threshold
    if config.segmentation_method in (SegmentationMethod.BACKGROUND_RELATIVE, SegmentationMethod.ASSISTED):
        delta = max(0.1, float(config.sensitivity_k_delta))
        for tag, k_new in (
            ("threshold_minus", max(0.2, config.bg_k_sigma - delta)),
            ("threshold_plus", config.bg_k_sigma + delta),
        ):
            cfg_v = replace(config, bg_k_sigma=k_new, run_sensitivity=False)
            m_v, _, _ = generate_segmentation_mask(
                plane,
                config=cfg_v,
                working_roi_mask=working_roi_mask,
                bg_level=bg_level,
                bg_sigma=bg_sigma,
            )
            pm_v, _, _ = audit_mask_topology(
                m_v,
                method_used=cfg_v.segmentation_method,
                threshold_used=None,
                selected_component_index=config.selected_component_index,
            )
            if np.count_nonzero(pm_v) >= 3:
                variants_masks[tag] = pm_v
    elif config.segmentation_method == SegmentationMethod.GLOBAL_THRESHOLD and config.manual_threshold is not None:
        step = max(1.0, abs(float(config.manual_threshold)) * 0.05)
        for tag, thr_new in (
            ("threshold_minus", float(config.manual_threshold) - step),
            ("threshold_plus", float(config.manual_threshold) + step),
        ):
            cfg_v = replace(config, manual_threshold=thr_new, run_sensitivity=False)
            m_v, _, _ = generate_segmentation_mask(
                plane,
                config=cfg_v,
                working_roi_mask=working_roi_mask,
                bg_level=bg_level,
                bg_sigma=bg_sigma,
            )
            pm_v, _, _ = audit_mask_topology(
                m_v,
                method_used=cfg_v.segmentation_method,
                threshold_used=thr_new,
                selected_component_index=config.selected_component_index,
            )
            if np.count_nonzero(pm_v) >= 3:
                variants_masks[tag] = pm_v

    results: list[SensitivityVariant] = []
    for name, vm in variants_masks.items():
        area_v = int(np.count_nonzero(vm))
        cl_v = extract_centerline(
            vm,
            min_spur_length_px=config.min_spur_length_px,
            manual_endpoint_a=config.manual_endpoint_a,
            manual_endpoint_b=config.manual_endpoint_b,
            calibration=config.calibration,
        )
        th_v = measure_crescent_thickness(
            vm,
            cl_v,
            sampling_step_px=max(2.0, config.cross_section_step_px),
            endpoint_guard_percent=config.endpoint_guard_percent,
            calibration=config.calibration,
        )
        max_th = th_v.cross_section_full_px.max_val
        mean_th = th_v.cross_section_interior_px.mean_val or th_v.cross_section_full_px.mean_val
        results.append(
            SensitivityVariant(
                variant_name=name,
                area_px=area_v,
                centerline_length_px=cl_v.path_length_px,
                max_thickness_px=max_th,
                mean_thickness_px=mean_th,
                delta_area_pct=_pct_delta(float(area_v), float(base_area)),
                delta_length_pct=_pct_delta(cl_v.path_length_px, base_length),
                delta_max_thickness_pct=_pct_delta(max_th, base_max_thick),
            )
        )

    return tuple(results), variants_masks


def run_phase2_analysis(
    snapshot: QuantitativeSourceSnapshot,
    *,
    config: Phase2Config | None = None,
    working_roi_mask: np.ndarray | None = None,
    manual_mask: np.ndarray | None = None,
    bg_level: float | None = None,
    bg_sigma: float | None = None,
) -> Phase2Result:
    """Menjalankan mesin penuh Phase 2 — Crescent Morphometry secara non-destruktif."""
    t0 = time.perf_counter()
    cfg = config or Phase2Config()
    eff_channel = cfg.channel if snapshot.is_color else snapshot.available_channels()[0]

    plane, _ch_desc, ch_warns = extract_analysis_plane(snapshot, eff_channel)
    warnings: list[str] = list(snapshot.warnings) + list(ch_warns)

    # 1. Segmentasi (atau pakai mask manual terverifikasi)
    full_mask, thr_used, seg_warns = generate_segmentation_mask(
        plane,
        config=cfg,
        working_roi_mask=working_roi_mask,
        manual_mask=manual_mask,
        bg_level=bg_level,
        bg_sigma=bg_sigma,
    )
    warnings.extend(seg_warns)

    # 2. Audit topologi tanpa auto-merge
    primary_mask, quality, contours_xy = audit_mask_topology(
        full_mask,
        method_used=cfg.segmentation_method,
        threshold_used=thr_used,
        selected_component_index=cfg.selected_component_index,
    )
    warnings.extend(quality.warnings)

    if quality.primary_component_pixels == 0:
        return Phase2Result(
            filename=snapshot.filename,
            source_domain=snapshot.source_domain,
            data_class=snapshot.data_class,
            channel_used=eff_channel,
            image_width=snapshot.width,
            image_height=snapshot.height,
            config=cfg,
            full_mask=full_mask,
            primary_mask=primary_mask,
            contours_xy=contours_xy,
            quality=quality,
            dimensions=None,
            centerline=None,
            thickness=None,
            sensitivity=(),
            warnings=tuple(dict.fromkeys(warnings)),
            elapsed_ms=(time.perf_counter() - t0) * 1000.0,
        )

    # 3. Area, dimensi, Feret, kontur, dan regionprops
    dims = compute_dimensions_and_morphology(primary_mask, calibration=cfg.calibration)

    # 4. Centerline & panjang sabit
    centerline = extract_centerline(
        primary_mask,
        min_spur_length_px=cfg.min_spur_length_px,
        manual_endpoint_a=cfg.manual_endpoint_a,
        manual_endpoint_b=cfg.manual_endpoint_b,
        calibration=cfg.calibration,
    )
    warnings.extend(centerline.warnings)

    # 5. Profil ketebalan (Perpendicular Cross-Section & EDT)
    thickness = measure_crescent_thickness(
        primary_mask,
        centerline,
        sampling_step_px=cfg.cross_section_step_px,
        endpoint_guard_percent=cfg.endpoint_guard_percent,
        calibration=cfg.calibration,
    )
    warnings.extend(thickness.warnings)

    # 6. Analisis sensitivitas segmentasi
    sens_variants: tuple[SensitivityVariant, ...] = ()
    sens_masks: dict[str, np.ndarray] = {}
    if cfg.run_sensitivity:
        sens_variants, sens_masks = _run_sensitivity_variants(
            plane=plane,
            primary_mask=primary_mask,
            config=cfg,
            working_roi_mask=working_roi_mask,
            bg_level=bg_level,
            bg_sigma=bg_sigma,
            base_area=dims.mask_area_px,
            base_length=centerline.path_length_px,
            base_max_thick=thickness.cross_section_full_px.max_val,
        )

    return Phase2Result(
        filename=snapshot.filename,
        source_domain=snapshot.source_domain,
        data_class=snapshot.data_class,
        channel_used=eff_channel,
        image_width=snapshot.width,
        image_height=snapshot.height,
        config=cfg,
        full_mask=full_mask,
        primary_mask=primary_mask,
        contours_xy=contours_xy,
        sensitivity_masks=sens_masks,
        quality=quality,
        dimensions=dims,
        centerline=centerline,
        thickness=thickness,
        sensitivity=sens_variants,
        warnings=tuple(dict.fromkeys(warnings)),
        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
    )
