"""Ekspor publik modul Automatic Stacking Engine HILALONE (Sub-Tahap 3A).

Menggunakan lazy import (PEP 562) agar pemanggilan ``hilalone.processing.stacking.models``
saat startup tidak memuat ``engine``, ``flat_calibration``, ``video_reader``, maupun ``av`` (PyAV)
sebelum fitur stacking/kalibrasi benar-benar dijalankan.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from hilalone.processing.stacking.engine import (
        AutomaticStackingEngine,
        build_normalized_frame_weights,
        compute_single_frame_quality_metrics,
        run_stacking_on_sequence,
    )
    from hilalone.processing.stacking.flat_calibration import (
        NORMALIZATION_FORMULA_TEXT,
        apply_flat_calibration,
        build_unapplied_flat_report,
        check_flat_compatibility,
        compute_flat_pixel_statistics,
        load_master_flat_auto,
        load_master_flat_from_sequence,
        load_single_master_flat,
        run_flat_calibration_on_sequence,
        validate_and_prepare_master_flat,
    )
    from hilalone.processing.stacking.models import (
        STACKING_PROFILE_CONFIGS,
        ExcludedFrameRecord,
        FlatCalibrationReport,
        FlatCompatibilityCheckResult,
        FrameQualityMetrics,
        FrameShiftMeasurement,
        LoadedMasterFlat,
        PositionStabilityReport,
        PositionStabilityStatus,
        PreStackValidationReport,
        StackingAlgorithm,
        StackingCancelledError,
        StackingConfirmationRequiredError,
        StackingError,
        StackingProfile,
        StackingProfileConfig,
        StackingResult,
        get_stacking_profile_config,
    )
    from hilalone.processing.stacking.validator import (
        DEFAULT_SHIFT_THRESHOLD_PX,
        measure_frame_translation_readonly,
        measure_sequence_position_stability,
        validate_sequence_for_stacking,
    )

_LAZY_EXPORTS: dict[str, tuple[str, str]] = {
    "AutomaticStackingEngine": ("hilalone.processing.stacking.engine", "AutomaticStackingEngine"),
    "build_normalized_frame_weights": ("hilalone.processing.stacking.engine", "build_normalized_frame_weights"),
    "compute_single_frame_quality_metrics": ("hilalone.processing.stacking.engine", "compute_single_frame_quality_metrics"),
    "run_stacking_on_sequence": ("hilalone.processing.stacking.engine", "run_stacking_on_sequence"),
    "NORMALIZATION_FORMULA_TEXT": ("hilalone.processing.stacking.flat_calibration", "NORMALIZATION_FORMULA_TEXT"),
    "apply_flat_calibration": ("hilalone.processing.stacking.flat_calibration", "apply_flat_calibration"),
    "build_unapplied_flat_report": ("hilalone.processing.stacking.flat_calibration", "build_unapplied_flat_report"),
    "check_flat_compatibility": ("hilalone.processing.stacking.flat_calibration", "check_flat_compatibility"),
    "compute_flat_pixel_statistics": ("hilalone.processing.stacking.flat_calibration", "compute_flat_pixel_statistics"),
    "load_master_flat_auto": ("hilalone.processing.stacking.flat_calibration", "load_master_flat_auto"),
    "load_master_flat_from_sequence": ("hilalone.processing.stacking.flat_calibration", "load_master_flat_from_sequence"),
    "load_single_master_flat": ("hilalone.processing.stacking.flat_calibration", "load_single_master_flat"),
    "run_flat_calibration_on_sequence": ("hilalone.processing.stacking.flat_calibration", "run_flat_calibration_on_sequence"),
    "validate_and_prepare_master_flat": ("hilalone.processing.stacking.flat_calibration", "validate_and_prepare_master_flat"),
    "STACKING_PROFILE_CONFIGS": ("hilalone.processing.stacking.models", "STACKING_PROFILE_CONFIGS"),
    "ExcludedFrameRecord": ("hilalone.processing.stacking.models", "ExcludedFrameRecord"),
    "FlatCalibrationReport": ("hilalone.processing.stacking.models", "FlatCalibrationReport"),
    "FlatCompatibilityCheckResult": ("hilalone.processing.stacking.models", "FlatCompatibilityCheckResult"),
    "FrameQualityMetrics": ("hilalone.processing.stacking.models", "FrameQualityMetrics"),
    "FrameShiftMeasurement": ("hilalone.processing.stacking.models", "FrameShiftMeasurement"),
    "LoadedMasterFlat": ("hilalone.processing.stacking.models", "LoadedMasterFlat"),
    "PositionStabilityReport": ("hilalone.processing.stacking.models", "PositionStabilityReport"),
    "PositionStabilityStatus": ("hilalone.processing.stacking.models", "PositionStabilityStatus"),
    "PreStackValidationReport": ("hilalone.processing.stacking.models", "PreStackValidationReport"),
    "StackingAlgorithm": ("hilalone.processing.stacking.models", "StackingAlgorithm"),
    "StackingCancelledError": ("hilalone.processing.stacking.models", "StackingCancelledError"),
    "StackingConfirmationRequiredError": ("hilalone.processing.stacking.models", "StackingConfirmationRequiredError"),
    "StackingError": ("hilalone.processing.stacking.models", "StackingError"),
    "StackingProfile": ("hilalone.processing.stacking.models", "StackingProfile"),
    "StackingProfileConfig": ("hilalone.processing.stacking.models", "StackingProfileConfig"),
    "StackingResult": ("hilalone.processing.stacking.models", "StackingResult"),
    "get_stacking_profile_config": ("hilalone.processing.stacking.models", "get_stacking_profile_config"),
    "DEFAULT_SHIFT_THRESHOLD_PX": ("hilalone.processing.stacking.validator", "DEFAULT_SHIFT_THRESHOLD_PX"),
    "measure_frame_translation_readonly": ("hilalone.processing.stacking.validator", "measure_frame_translation_readonly"),
    "measure_sequence_position_stability": ("hilalone.processing.stacking.validator", "measure_sequence_position_stability"),
    "validate_sequence_for_stacking": ("hilalone.processing.stacking.validator", "validate_sequence_for_stacking"),
}

__all__ = sorted(_LAZY_EXPORTS.keys())


def __getattr__(name: str) -> Any:
    target = _LAZY_EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    mod_name, attr_name = target
    mod = importlib.import_module(mod_name)
    val = getattr(mod, attr_name)
    globals()[name] = val
    return val
