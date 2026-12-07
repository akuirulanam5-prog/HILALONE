"""Modul Automatic Hilal Detection (AHD) ALPHA HILALONE.

Disediakan dengan pemisahan ketat antara:
  * ``models``        : Definisi status, identitas citra, parameter, dan bounding box.
  * ``input_adapter`` : Konverter array aktif (FITS/TIFF/RAW/PNG/JPEG/Video/SER) -> BGR uint8.
  * ``tta_fusion``    : Pemetaan invers 4-sudut & class-aware NMS tanpa mengubah skor raw YOLO.
  * ``cache``         : Persistent in-memory bounded LRU display & diagnostic cache terpisah.
  * ``detector``      : Lazy loader YOLO11n (Ultralytics) untuk Standard Scan & Deep Scan TTA.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
import importlib

from hilalone.ahd.cache import AhdCacheKey, AhdDiagnosticCacheKey, AhdInferenceCache
from hilalone.ahd.models import (
    AHD_ALPHA_DISCLAIMER,
    AHD_COLOR_LUMINANCE,
    AHD_COLOR_ORIGINAL,
    AHD_CONFIDENCE_PRESETS,
    AHD_DEEP_SCAN_SCALES,
    AHD_DEFAULT_CONF,
    AHD_DEFAULT_IMGSZ,
    AHD_DEFAULT_IOU,
    AHD_DEFAULT_METADATA_REL_PATH,
    AHD_DEFAULT_MODEL_REL_PATH,
    AHD_DEFAULT_PREPROCESSING_MODE,
    AHD_DEFAULT_SCAN_MODE,
    AHD_DIAGNOSTIC_CONF_FLOOR,
    AHD_ENV_CONF,
    AHD_ENV_IMGSZ,
    AHD_ENV_IOU,
    AHD_ENV_MODEL_PATH,
    AHD_ENV_PREPROCESSING_MODE,
    AHD_ENV_SCAN_MODE,
    AHD_FALLBACK_MODEL_REL_PATH,
    AHD_LEGACY_EXP1_MODEL_REL_PATH,
    AHD_MAX_DIAGNOSTIC_CANDIDATES,
    AHD_MODEL_EXPERIMENT,
    AHD_MODEL_NAME,
    AHD_ORIENTATIONS,
    AHD_PREPROC_AREA_LETTERBOX,
    AHD_PREPROC_DIRECT_LINEAR,
    AHD_SCAN_MODE_DEEP,
    AHD_SCAN_MODE_DEEP_FULL,
    AHD_SCAN_MODE_PRESETS,
    AHD_SCAN_MODE_STANDARD,
    AHD_TOOLTIP_TEXT,
    AhdDetectionBox,
    AhdImageIdentity,
    AhdInferenceParams,
    AhdInferenceResult,
    AhdStatus,
    AhdViewAuditRecord,
    load_default_ahd_params,
)

if TYPE_CHECKING:
    from hilalone.ahd.input_adapter import (
        AhdInputConversionError,
        AhdPreparedInput,
        prepare_ahd_bgr_input,
    )
    from hilalone.ahd.tta_fusion import (
        TtaFusionOutput,
        compute_box_iou,
        fuse_tta_candidates,
        inverse_transform_box_corners,
    )
    from hilalone.ahd.detector import (
        AhdDetector,
        AhdModelError,
        compute_model_fingerprint,
        compute_model_sha256,
        get_shared_ahd_detector,
        load_ahd_model_metadata,
        resolve_ahd_fallback_model_path,
        resolve_ahd_legacy_exp1_model_path,
        resolve_ahd_model_path,
    )

__all__ = [
    "AHD_ALPHA_DISCLAIMER",
    "AHD_COLOR_LUMINANCE",
    "AHD_COLOR_ORIGINAL",
    "AHD_CONFIDENCE_PRESETS",
    "AHD_DEEP_SCAN_SCALES",
    "AHD_DEFAULT_CONF",
    "AHD_DEFAULT_IMGSZ",
    "AHD_DEFAULT_IOU",
    "AHD_DEFAULT_METADATA_REL_PATH",
    "AHD_DEFAULT_MODEL_REL_PATH",
    "AHD_DEFAULT_PREPROCESSING_MODE",
    "AHD_DEFAULT_SCAN_MODE",
    "AHD_DIAGNOSTIC_CONF_FLOOR",
    "AHD_ENV_CONF",
    "AHD_ENV_IMGSZ",
    "AHD_ENV_IOU",
    "AHD_ENV_MODEL_PATH",
    "AHD_ENV_PREPROCESSING_MODE",
    "AHD_ENV_SCAN_MODE",
    "AHD_FALLBACK_MODEL_REL_PATH",
    "AHD_LEGACY_EXP1_MODEL_REL_PATH",
    "AHD_MAX_DIAGNOSTIC_CANDIDATES",
    "AHD_MODEL_EXPERIMENT",
    "AHD_MODEL_NAME",
    "AHD_ORIENTATIONS",
    "AHD_PREPROC_AREA_LETTERBOX",
    "AHD_PREPROC_DIRECT_LINEAR",
    "AHD_SCAN_MODE_DEEP",
    "AHD_SCAN_MODE_DEEP_FULL",
    "AHD_SCAN_MODE_PRESETS",
    "AHD_SCAN_MODE_STANDARD",
    "AHD_TOOLTIP_TEXT",
    "AhdCacheKey",
    "AhdDetectionBox",
    "AhdDetector",
    "AhdDiagnosticCacheKey",
    "AhdImageIdentity",
    "AhdInferenceCache",
    "AhdInferenceParams",
    "AhdInferenceResult",
    "AhdInputConversionError",
    "AhdModelError",
    "AhdPreparedInput",
    "AhdStatus",
    "AhdViewAuditRecord",
    "TtaFusionOutput",
    "compute_box_iou",
    "compute_model_fingerprint",
    "compute_model_sha256",
    "fuse_tta_candidates",
    "get_shared_ahd_detector",
    "inverse_transform_box_corners",
    "load_ahd_model_metadata",
    "load_default_ahd_params",
    "prepare_ahd_bgr_input",
    "resolve_ahd_fallback_model_path",
    "resolve_ahd_legacy_exp1_model_path",
    "resolve_ahd_model_path",
]


_LAZY_AHD_EXPORTS: dict[str, tuple[str, str]] = {
    "AhdInputConversionError": ("hilalone.ahd.input_adapter", "AhdInputConversionError"),
    "AhdPreparedInput": ("hilalone.ahd.input_adapter", "AhdPreparedInput"),
    "prepare_ahd_bgr_input": ("hilalone.ahd.input_adapter", "prepare_ahd_bgr_input"),
    "TtaFusionOutput": ("hilalone.ahd.tta_fusion", "TtaFusionOutput"),
    "compute_box_iou": ("hilalone.ahd.tta_fusion", "compute_box_iou"),
    "fuse_tta_candidates": ("hilalone.ahd.tta_fusion", "fuse_tta_candidates"),
    "inverse_transform_box_corners": ("hilalone.ahd.tta_fusion", "inverse_transform_box_corners"),
    "AhdDetector": ("hilalone.ahd.detector", "AhdDetector"),
    "AhdModelError": ("hilalone.ahd.detector", "AhdModelError"),
    "compute_model_fingerprint": ("hilalone.ahd.detector", "compute_model_fingerprint"),
    "compute_model_sha256": ("hilalone.ahd.detector", "compute_model_sha256"),
    "get_shared_ahd_detector": ("hilalone.ahd.detector", "get_shared_ahd_detector"),
    "load_ahd_model_metadata": ("hilalone.ahd.detector", "load_ahd_model_metadata"),
    "resolve_ahd_fallback_model_path": ("hilalone.ahd.detector", "resolve_ahd_fallback_model_path"),
    "resolve_ahd_legacy_exp1_model_path": ("hilalone.ahd.detector", "resolve_ahd_legacy_exp1_model_path"),
    "resolve_ahd_model_path": ("hilalone.ahd.detector", "resolve_ahd_model_path"),
}


def __getattr__(name: str) -> Any:
    target = _LAZY_AHD_EXPORTS.get(name)
    if target is not None:
        mod_name, attr_name = target
        mod = importlib.import_module(mod_name)
        val = getattr(mod, attr_name)
        globals()[name] = val
        return val
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
