"""Paket Quantitative Hilal Analysis Engine (Phase 1 + Phase 2 + Phase 3) untuk HILALONE.

Terdiri dari:
  * Core bersama: manajemen sumber citra (Class A/B/C/D) & ROI non-destruktif
  * Phase 1 (``phase1``): Photometric Analysis (SNR, CNR, Contrast, Multi-Background, MAD)
  * Phase 2 (``phase2``): Crescent Morphometry (Segmentation, Centerline, Thickness, Feret, Calibration)
  * Phase 3 (``phase3``): Geometrical & Curvature Characterization (Circle/Ellipse Fit, Arc 180°, Curvature)
"""

from hilalone.quantitative.data_source import (
    AnalysisChannel,
    DataQualityClass,
    DetectorCalibrationParams,
    QuantitativeSourceSnapshot,
    SourceDomain,
    SourceLayerKind,
    build_source_snapshot,
    extract_analysis_plane,
)
from hilalone.quantitative.phase1 import (
    PhotometricConfig,
    PhotometricResult,
    run_photometric_analysis,
)
from hilalone.quantitative.phase2 import (
    Phase2Config,
    Phase2Result,
    PixelScaleCalibration,
    run_phase2_analysis,
)
from hilalone.quantitative.phase3 import (
    Phase3Config,
    Phase3Result,
    run_phase3_analysis,
    run_phase3_from_phase2,
)
from hilalone.quantitative.roi import (
    QuantitativeRoiSet,
    RoiKind,
    RoiRegion,
    RoiShapeType,
    detect_roi_overlap,
)

__all__ = [
    "AnalysisChannel",
    "DataQualityClass",
    "DetectorCalibrationParams",
    "Phase2Config",
    "Phase2Result",
    "Phase3Config",
    "Phase3Result",
    "PhotometricConfig",
    "PhotometricResult",
    "PixelScaleCalibration",
    "QuantitativeRoiSet",
    "QuantitativeSourceSnapshot",
    "RoiKind",
    "RoiRegion",
    "RoiShapeType",
    "SourceDomain",
    "SourceLayerKind",
    "build_source_snapshot",
    "detect_roi_overlap",
    "extract_analysis_plane",
    "run_phase2_analysis",
    "run_phase3_analysis",
    "run_phase3_from_phase2",
    "run_photometric_analysis",
]
