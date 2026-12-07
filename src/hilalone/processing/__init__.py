"""Paket pemrosesan citra ilmiah HILALONE.

Berisi modul-modul pemrosesan modular yang terpisah sepenuhnya dari antarmuka GUI:
  * ``stacking`` : Automatic Stacking Engine (Basic, Medium, High).
  * ``background_engine`` : Engine 1 — Background Extraction (Polinomial, RBF, Protected ROI).
  * ``enhancement_engine`` : Engine 2 — Image Enhancement (CLAHE).
  * ``histogram_engine`` : Engine 3 — Histogram Transformation (Linear, Asinh, GHS, MTF).
  * ``profile_manager`` : Profile Manager (UnifiedProfileConfig Basic/Medium/High).
  * ``processing_pipeline`` : Processing Orchestrator (Single & Multi-frame pipeline).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from hilalone.processing.background_engine import (
        build_combined_protected_mask,
        render_background_overlay_preview,
        run_background_extraction,
    )
    from hilalone.processing.enhancement_engine import run_image_enhancement
    from hilalone.processing.histogram_engine import (
        apply_asinh_stretch,
        apply_ghs_stretch,
        apply_mtf,
        compute_robust_percentile_limits,
        render_histogram_chart_qimage,
        run_histogram_transformation,
        solve_mtf_parameter_for_target_median,
    )
    from hilalone.processing.processing_history import (
        build_pipeline_history_dict,
        populate_fits_header_for_pipeline,
    )
    from hilalone.processing.processing_models import (
        BackgroundExtractionConfig,
        BackgroundExtractionResult,
        BackgroundModelMethod,
        BackgroundResidualStats,
        BackgroundSamplePoint,
        EnhancementMethod,
        HistogramData,
        HistogramTransformConfig,
        HistogramTransformResult,
        ImageEnhancementConfig,
        ImageEnhancementResult,
        PipelineResult,
        PipelineStage,
        PreviewMode,
        ProcessingCancelledError,
        ProcessingError,
        ProcessingProfile,
        ProtectedRegionROI,
        StageExecutionRecord,
        StageStatus,
        StretchMethod,
    )
    from hilalone.processing.processing_pipeline import ProcessingPipelineOrchestrator
    from hilalone.processing.profile_manager import (
        UNIFIED_PROFILE_CONFIGS,
        UnifiedProfileConfig,
        customize_profile_config,
        get_unified_profile_config,
    )

_LAZY_EXPORTS: dict[str, tuple[str, str]] = {
    "build_combined_protected_mask": ("hilalone.processing.background_engine", "build_combined_protected_mask"),
    "render_background_overlay_preview": ("hilalone.processing.background_engine", "render_background_overlay_preview"),
    "run_background_extraction": ("hilalone.processing.background_engine", "run_background_extraction"),
    "run_image_enhancement": ("hilalone.processing.enhancement_engine", "run_image_enhancement"),
    "apply_asinh_stretch": ("hilalone.processing.histogram_engine", "apply_asinh_stretch"),
    "apply_ghs_stretch": ("hilalone.processing.histogram_engine", "apply_ghs_stretch"),
    "apply_mtf": ("hilalone.processing.histogram_engine", "apply_mtf"),
    "compute_robust_percentile_limits": ("hilalone.processing.histogram_engine", "compute_robust_percentile_limits"),
    "render_histogram_chart_qimage": ("hilalone.processing.histogram_engine", "render_histogram_chart_qimage"),
    "run_histogram_transformation": ("hilalone.processing.histogram_engine", "run_histogram_transformation"),
    "solve_mtf_parameter_for_target_median": ("hilalone.processing.histogram_engine", "solve_mtf_parameter_for_target_median"),
    "build_pipeline_history_dict": ("hilalone.processing.processing_history", "build_pipeline_history_dict"),
    "populate_fits_header_for_pipeline": ("hilalone.processing.processing_history", "populate_fits_header_for_pipeline"),
    "BackgroundExtractionConfig": ("hilalone.processing.processing_models", "BackgroundExtractionConfig"),
    "BackgroundExtractionResult": ("hilalone.processing.processing_models", "BackgroundExtractionResult"),
    "BackgroundModelMethod": ("hilalone.processing.processing_models", "BackgroundModelMethod"),
    "BackgroundResidualStats": ("hilalone.processing.processing_models", "BackgroundResidualStats"),
    "BackgroundSamplePoint": ("hilalone.processing.processing_models", "BackgroundSamplePoint"),
    "EnhancementMethod": ("hilalone.processing.processing_models", "EnhancementMethod"),
    "HistogramData": ("hilalone.processing.processing_models", "HistogramData"),
    "HistogramTransformConfig": ("hilalone.processing.processing_models", "HistogramTransformConfig"),
    "HistogramTransformResult": ("hilalone.processing.processing_models", "HistogramTransformResult"),
    "ImageEnhancementConfig": ("hilalone.processing.processing_models", "ImageEnhancementConfig"),
    "ImageEnhancementResult": ("hilalone.processing.processing_models", "ImageEnhancementResult"),
    "PipelineResult": ("hilalone.processing.processing_models", "PipelineResult"),
    "PipelineStage": ("hilalone.processing.processing_models", "PipelineStage"),
    "PreviewMode": ("hilalone.processing.processing_models", "PreviewMode"),
    "ProcessingCancelledError": ("hilalone.processing.processing_models", "ProcessingCancelledError"),
    "ProcessingError": ("hilalone.processing.processing_models", "ProcessingError"),
    "ProcessingProfile": ("hilalone.processing.processing_models", "ProcessingProfile"),
    "ProtectedRegionROI": ("hilalone.processing.processing_models", "ProtectedRegionROI"),
    "StageExecutionRecord": ("hilalone.processing.processing_models", "StageExecutionRecord"),
    "StageStatus": ("hilalone.processing.processing_models", "StageStatus"),
    "StretchMethod": ("hilalone.processing.processing_models", "StretchMethod"),
    "ProcessingPipelineOrchestrator": ("hilalone.processing.processing_pipeline", "ProcessingPipelineOrchestrator"),
    "UNIFIED_PROFILE_CONFIGS": ("hilalone.processing.profile_manager", "UNIFIED_PROFILE_CONFIGS"),
    "UnifiedProfileConfig": ("hilalone.processing.profile_manager", "UnifiedProfileConfig"),
    "customize_profile_config": ("hilalone.processing.profile_manager", "customize_profile_config"),
    "get_unified_profile_config": ("hilalone.processing.profile_manager", "get_unified_profile_config"),
}


def __getattr__(name: str) -> Any:
    """Memuat modul/simbol pemrosesan secara malas (lazy) agar startup GUI tetap cepat."""
    target = _LAZY_EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    mod_name, attr_name = target
    import importlib

    mod = importlib.import_module(mod_name)
    val = getattr(mod, attr_name)
    globals()[name] = val
    return val

__all__ = [
    "UNIFIED_PROFILE_CONFIGS",
    "BackgroundExtractionConfig",
    "BackgroundExtractionResult",
    "BackgroundModelMethod",
    "BackgroundResidualStats",
    "BackgroundSamplePoint",
    "EnhancementMethod",
    "HistogramData",
    "HistogramTransformConfig",
    "HistogramTransformResult",
    "ImageEnhancementConfig",
    "ImageEnhancementResult",
    "PipelineResult",
    "PipelineStage",
    "PreviewMode",
    "ProcessingCancelledError",
    "ProcessingError",
    "ProcessingPipelineOrchestrator",
    "ProcessingProfile",
    "ProtectedRegionROI",
    "StageExecutionRecord",
    "StageStatus",
    "StretchMethod",
    "UnifiedProfileConfig",
    "apply_asinh_stretch",
    "apply_ghs_stretch",
    "apply_mtf",
    "build_combined_protected_mask",
    "build_pipeline_history_dict",
    "compute_robust_percentile_limits",
    "customize_profile_config",
    "get_unified_profile_config",
    "populate_fits_header_for_pipeline",
    "render_background_overlay_preview",
    "render_histogram_chart_qimage",
    "run_background_extraction",
    "run_histogram_transformation",
    "run_image_enhancement",
    "solve_mtf_parameter_for_target_median",
]
