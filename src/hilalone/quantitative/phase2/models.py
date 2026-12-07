"""Model data untuk Phase 2 — Crescent Morphometry Engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import numpy as np

from hilalone.quantitative.data_source import AnalysisChannel, DataQualityClass, SourceDomain


class SegmentationMethod(str, Enum):
    """Metode pembentukan mask segmentasi hilal (TIDAK pernah menggunakan YOLO bbox)."""

    MANUAL = "MANUAL"
    GLOBAL_THRESHOLD = "GLOBAL_THRESHOLD"
    OTSU = "OTSU"
    BACKGROUND_RELATIVE = "BACKGROUND_RELATIVE"
    ADAPTIVE_LOCAL = "ADAPTIVE_LOCAL"
    ASSISTED = "ASSISTED"


class SignalPolarity(str, Enum):
    """Polaritas intensitas hilal terhadap background langit."""

    BRIGHTER_THAN_BG = "BRIGHTER_THAN_BG"
    DARKER_THAN_BG = "DARKER_THAN_BG"
    MANUAL_RANGE = "MANUAL_RANGE"


class CalibrationUnit(str, Enum):
    """Satuan kalibrasi skala piksel opsional (default: PIXEL)."""

    PIXEL = "px"
    ARCSEC = "arcsec"
    ARCMIN = "arcmin"
    MM = "mm"


@dataclass(frozen=True)
class PixelScaleCalibration:
    """Kalibrasi skala piksel opsional, mendukung skala anisotropik (X dan Y terpisah)."""

    enabled: bool = False
    unit: CalibrationUnit = CalibrationUnit.PIXEL
    scale_x: float = 1.0  # unit per piksel sepanjang sumbu X
    scale_y: float = 1.0  # unit per piksel sepanjang sumbu Y
    source_note: str = "Pixel space (uncalibrated)"

    @property
    def is_anisotropic(self) -> bool:
        return self.enabled and abs(self.scale_x - self.scale_y) > 1e-9

    @property
    def area_scale(self) -> float:
        return (self.scale_x * self.scale_y) if self.enabled else 1.0

    @property
    def unit_label(self) -> str:
        return self.unit.value if self.enabled else "px"

    def to_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "unit": self.unit_label,
            "scale_x": float(self.scale_x),
            "scale_y": float(self.scale_y),
            "is_anisotropic": self.is_anisotropic,
            "source_note": self.source_note,
        }


@dataclass(frozen=True)
class Phase2Config:
    """Konfigurasi perhitungan Phase 2 — Crescent Morphometry."""

    channel: AnalysisChannel = AnalysisChannel.LUMINANCE
    segmentation_method: SegmentationMethod = SegmentationMethod.BACKGROUND_RELATIVE
    polarity: SignalPolarity = SignalPolarity.BRIGHTER_THAN_BG
    bg_k_sigma: float = 2.5  # T = B ± k * sigma_b
    manual_threshold: float | None = None
    manual_range_low: float | None = None
    manual_range_high: float | None = None
    adaptive_block_size: int = 31
    adaptive_offset: float = 0.0
    min_spur_length_px: float = 4.0
    cross_section_step_px: float = 2.0
    endpoint_guard_percent: float = 5.0  # 5% di kedua ujung untuk statistik interior
    manual_endpoint_a: tuple[float, float] | None = None
    manual_endpoint_b: tuple[float, float] | None = None
    calibration: PixelScaleCalibration = field(default_factory=PixelScaleCalibration)
    run_sensitivity: bool = True
    sensitivity_k_delta: float = 0.5
    selected_component_index: int | None = None  # None = komponen terbesar

    def to_dict(self) -> dict[str, Any]:
        return {
            "channel": self.channel.value,
            "segmentation_method": self.segmentation_method.value,
            "polarity": self.polarity.value,
            "bg_k_sigma": float(self.bg_k_sigma),
            "manual_threshold": self.manual_threshold,
            "manual_range_low": self.manual_range_low,
            "manual_range_high": self.manual_range_high,
            "adaptive_block_size": int(self.adaptive_block_size),
            "adaptive_offset": float(self.adaptive_offset),
            "min_spur_length_px": float(self.min_spur_length_px),
            "cross_section_step_px": float(self.cross_section_step_px),
            "endpoint_guard_percent": float(self.endpoint_guard_percent),
            "manual_endpoint_a": list(self.manual_endpoint_a) if self.manual_endpoint_a else None,
            "manual_endpoint_b": list(self.manual_endpoint_b) if self.manual_endpoint_b else None,
            "calibration": self.calibration.to_dict(),
            "run_sensitivity": self.run_sensitivity,
            "sensitivity_k_delta": float(self.sensitivity_k_delta),
        }


@dataclass(frozen=True)
class SegmentationQuality:
    """Audit topologi & kualitas mask segmentasi."""

    total_mask_pixels: int
    primary_component_pixels: int
    connected_components: int
    hole_count: int
    touches_border: bool
    threshold_used: float | None
    method_used: SegmentationMethod
    component_areas: tuple[int, ...] = ()
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_mask_pixels": self.total_mask_pixels,
            "primary_component_pixels": self.primary_component_pixels,
            "connected_components": self.connected_components,
            "hole_count": self.hole_count,
            "touches_border": self.touches_border,
            "threshold_used": self.threshold_used,
            "method_used": self.method_used.value,
            "component_areas": list(self.component_areas),
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True)
class CenterlineResult:
    """Hasil ekstraksi centerline terurut (P0 -> Pn) dari mask sabit."""

    points_xy: tuple[tuple[float, float], ...]  # Koordinat citra sumber (x, y)
    arc_positions_px: tuple[float, ...]  # Jarak kumulatif sepanjang centerline (px)
    arc_positions_cal: tuple[float, ...]  # Jarak kumulatif terkalibrasi
    endpoint_a: tuple[float, float] | None
    endpoint_b: tuple[float, float] | None
    endpoints_manual: bool
    path_length_px: float | None
    path_length_cal: float | None
    chord_length_px: float | None
    chord_length_cal: float | None
    skeleton_pixel_count: int
    pruned_spur_pixels: int
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "point_count": len(self.points_xy),
            "endpoint_a": list(self.endpoint_a) if self.endpoint_a else None,
            "endpoint_b": list(self.endpoint_b) if self.endpoint_b else None,
            "endpoints_manual": self.endpoints_manual,
            "path_length_px": self.path_length_px,
            "path_length_cal": self.path_length_cal,
            "chord_length_px": self.chord_length_px,
            "chord_length_cal": self.chord_length_cal,
            "skeleton_pixel_count": self.skeleton_pixel_count,
            "pruned_spur_pixels": self.pruned_spur_pixels,
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True)
class CrossSectionSample:
    """Satu irisan tegak lurus ketebalan sabit pada posisi arc-length tertentu."""

    sample_index: int
    arc_position_px: float
    arc_fraction: float  # 0.0..1.0
    center_xy: tuple[float, float]
    normal_xy: tuple[float, float]
    p_pos_xy: tuple[float, float] | None
    p_neg_xy: tuple[float, float] | None
    cross_section_width_px: float | None
    cross_section_width_cal: float | None
    edt_width_px: float | None
    edt_width_cal: float | None
    is_interior: bool
    valid: bool
    invalid_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "sample_index": self.sample_index,
            "arc_position_px": round(self.arc_position_px, 4),
            "arc_fraction": round(self.arc_fraction, 5),
            "center_xy": [round(self.center_xy[0], 3), round(self.center_xy[1], 3)],
            "normal_xy": [round(self.normal_xy[0], 5), round(self.normal_xy[1], 5)],
            "p_pos_xy": [round(self.p_pos_xy[0], 3), round(self.p_pos_xy[1], 3)] if self.p_pos_xy else None,
            "p_neg_xy": [round(self.p_neg_xy[0], 3), round(self.p_neg_xy[1], 3)] if self.p_neg_xy else None,
            "cross_section_width_px": self.cross_section_width_px,
            "cross_section_width_cal": self.cross_section_width_cal,
            "edt_width_px": self.edt_width_px,
            "edt_width_cal": self.edt_width_cal,
            "is_interior": self.is_interior,
            "valid": self.valid,
            "invalid_reason": self.invalid_reason,
        }


@dataclass(frozen=True)
class ThicknessSummaryStats:
    """Ringkasan statistik ketebalan (penuh maupun interior tanpa ujung tajam)."""

    sample_count: int
    valid_count: int
    invalid_count: int
    max_val: float | None
    min_val: float | None
    mean_val: float | None
    median_val: float | None
    std_val: float | None
    mad_val: float | None
    p10: float | None
    p25: float | None
    p75: float | None
    p90: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "sample_count": self.sample_count,
            "valid_count": self.valid_count,
            "invalid_count": self.invalid_count,
            "max": self.max_val,
            "min": self.min_val,
            "mean": self.mean_val,
            "median": self.median_val,
            "std": self.std_val,
            "mad": self.mad_val,
            "p10": self.p10,
            "p25": self.p25,
            "p75": self.p75,
            "p90": self.p90,
        }


@dataclass(frozen=True)
class ThicknessResult:
    """Hasil pengukuran ketebalan sabit (Perpendicular Cross-Section & EDT Medial-Axis)."""

    samples: tuple[CrossSectionSample, ...]
    cross_section_full_px: ThicknessSummaryStats
    cross_section_interior_px: ThicknessSummaryStats
    cross_section_full_cal: ThicknessSummaryStats
    cross_section_interior_cal: ThicknessSummaryStats
    edt_full_px: ThicknessSummaryStats
    edt_interior_px: ThicknessSummaryStats
    max_thickness_location_xy: tuple[float, float] | None
    endpoint_guard_percent: float
    sampling_step_px: float
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "sampling_step_px": self.sampling_step_px,
            "endpoint_guard_percent": self.endpoint_guard_percent,
            "max_thickness_location_xy": (
                list(self.max_thickness_location_xy) if self.max_thickness_location_xy else None
            ),
            "cross_section_full_px": self.cross_section_full_px.to_dict(),
            "cross_section_interior_px": self.cross_section_interior_px.to_dict(),
            "cross_section_full_cal": self.cross_section_full_cal.to_dict(),
            "cross_section_interior_cal": self.cross_section_interior_cal.to_dict(),
            "edt_full_px": self.edt_full_px.to_dict(),
            "edt_interior_px": self.edt_interior_px.to_dict(),
            "warnings": list(self.warnings),
            "sample_count": len(self.samples),
        }


@dataclass(frozen=True)
class DimensionalMorphologyResult:
    """Hasil pengukuran area, dimensi bounding, Feret, kontur, dan regionprops."""

    mask_area_px: int
    mask_area_cal: float
    contour_area_px: float
    contour_area_cal: float
    bbox_xyxy: tuple[int, int, int, int] | None  # (x0, y0, x1, y1)
    bbox_width_px: int
    bbox_height_px: int
    bbox_width_cal: float
    bbox_height_cal: float
    max_feret_px: float | None
    max_feret_cal: float | None
    max_feret_pair: tuple[tuple[float, float], tuple[float, float]] | None
    min_feret_px: float | None
    min_feret_cal: float | None
    centroid_xy: tuple[float, float] | None
    perimeter_px: float | None
    perimeter_cal: float | None
    major_axis_length_px: float | None
    minor_axis_length_px: float | None
    aspect_ratio: float | None
    solidity: float | None
    extent: float | None
    eccentricity: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "mask_area_px": self.mask_area_px,
            "mask_area_cal": self.mask_area_cal,
            "contour_area_px": self.contour_area_px,
            "contour_area_cal": self.contour_area_cal,
            "bbox_xyxy": list(self.bbox_xyxy) if self.bbox_xyxy else None,
            "bbox_width_px": self.bbox_width_px,
            "bbox_height_px": self.bbox_height_px,
            "bbox_width_cal": self.bbox_width_cal,
            "bbox_height_cal": self.bbox_height_cal,
            "max_feret_px": self.max_feret_px,
            "max_feret_cal": self.max_feret_cal,
            "max_feret_pair": (
                [list(self.max_feret_pair[0]), list(self.max_feret_pair[1])]
                if self.max_feret_pair
                else None
            ),
            "min_feret_px": self.min_feret_px,
            "min_feret_cal": self.min_feret_cal,
            "centroid_xy": list(self.centroid_xy) if self.centroid_xy else None,
            "perimeter_px": self.perimeter_px,
            "perimeter_cal": self.perimeter_cal,
            "major_axis_length_px": self.major_axis_length_px,
            "minor_axis_length_px": self.minor_axis_length_px,
            "aspect_ratio": self.aspect_ratio,
            "solidity": self.solidity,
            "extent": self.extent,
            "eccentricity": self.eccentricity,
        }


@dataclass(frozen=True)
class SensitivityVariant:
    """Satu varian perturbasi mask untuk analisis sensitivitas segmentasi."""

    variant_name: str  # mis. "erode_1px", "dilate_1px", "threshold_minus", "threshold_plus"
    area_px: int
    centerline_length_px: float | None
    max_thickness_px: float | None
    mean_thickness_px: float | None
    delta_area_pct: float | None
    delta_length_pct: float | None
    delta_max_thickness_pct: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "variant_name": self.variant_name,
            "area_px": self.area_px,
            "centerline_length_px": self.centerline_length_px,
            "max_thickness_px": self.max_thickness_px,
            "mean_thickness_px": self.mean_thickness_px,
            "delta_area_pct": self.delta_area_pct,
            "delta_length_pct": self.delta_length_pct,
            "delta_max_thickness_pct": self.delta_max_thickness_pct,
        }


@dataclass(frozen=True)
class Phase2Result:
    """Hasil lengkap Phase 2 — Crescent Morphometry Engine."""

    filename: str
    source_domain: SourceDomain
    data_class: DataQualityClass
    channel_used: AnalysisChannel
    image_width: int
    image_height: int
    config: Phase2Config

    # Mask & kontur (untuk overlay & downstream Phase 3)
    full_mask: np.ndarray  # bool (H, W)
    primary_mask: np.ndarray  # bool (H, W) komponen utama yang dianalisis
    contours_xy: tuple[tuple[tuple[float, float], ...], ...]
    sensitivity_masks: dict[str, np.ndarray] = field(default_factory=dict, repr=False)

    quality: SegmentationQuality | None = None
    dimensions: DimensionalMorphologyResult | None = None
    centerline: CenterlineResult | None = None
    thickness: ThicknessResult | None = None
    sensitivity: tuple[SensitivityVariant, ...] = ()
    warnings: tuple[str, ...] = ()
    elapsed_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "phase": "PHASE_2_CRESCENT_MORPHOMETRY",
            "source": {
                "filename": self.filename,
                "source_domain": self.source_domain.value,
                "data_class": self.data_class.value,
                "channel_used": self.channel_used.value,
                "image_width": self.image_width,
                "image_height": self.image_height,
            },
            "config": self.config.to_dict(),
            "segmentation_quality": self.quality.to_dict() if self.quality else None,
            "dimensions_and_morphology": self.dimensions.to_dict() if self.dimensions else None,
            "centerline": self.centerline.to_dict() if self.centerline else None,
            "thickness": self.thickness.to_dict() if self.thickness else None,
            "sensitivity": [v.to_dict() for v in self.sensitivity],
            "warnings": list(self.warnings),
            "elapsed_ms": round(float(self.elapsed_ms), 3),
        }
