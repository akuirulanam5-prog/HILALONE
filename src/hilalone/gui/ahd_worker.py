"""Worker QThread asinkron untuk menjalankan inferensi AHD ALPHA tanpa membekukan GUI."""

from __future__ import annotations

import threading

import numpy as np
from PySide6.QtCore import QObject, QThread, Signal

from hilalone.ahd.cache import AhdCacheKey
from hilalone.ahd.detector import AhdDetector
from hilalone.ahd.input_adapter import prepare_ahd_bgr_input
from hilalone.ahd.models import (
    AHD_SCAN_MODE_DEEP,
    AHD_SCAN_MODE_DEEP_FULL,
    AhdImageIdentity,
    AhdInferenceParams,
)


class AhdWorker(QThread):
    """Menjalankan konversi masukan dan inferensi YOLO11n (Standard / Deep Scan) di worker thread."""

    inference_finished = Signal(str, object, object)  # (cache_key_str, AhdCacheKey, AhdInferenceResult)
    inference_failed = Signal(str, str)  # (cache_key_str, error_message)
    progress_updated = Signal(str, str)  # (cache_key_str, progress_text)

    def __init__(
        self,
        *,
        cache_key_str: str,
        cache_key: AhdCacheKey,
        identity: AhdImageIdentity,
        detector: AhdDetector,
        params: AhdInferenceParams,
        raw_data: np.ndarray,
        demosaiced_rgb: np.ndarray | None = None,
        is_cfa_mosaic: bool = False,
        cfa_pattern_str: str | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.cache_key_str = str(cache_key_str)
        self.cache_key = cache_key
        self.identity = identity
        self._detector = detector
        self._params = params
        # Salin array agar thread inferensi sepenuhnya terisolasi dari data GUI/pipeline
        self._raw_data = np.array(raw_data, copy=True)
        self._demosaiced_rgb = np.array(demosaiced_rgb, copy=True) if demosaiced_rgb is not None else None
        self._is_cfa_mosaic = bool(is_cfa_mosaic)
        self._cfa_pattern_str = cfa_pattern_str
        self._abort_event = threading.Event()

    def request_abort(self) -> None:
        """Menandai worker agar menghentikan inferensi dan emisi hasil (mis. saat aplikasi ditutup)."""
        self._abort_event.set()

    @property
    def is_abort_requested(self) -> bool:
        return self._abort_event.is_set()

    def _emit_progress(self, message: str) -> None:
        if not self._abort_event.is_set():
            self.progress_updated.emit(self.cache_key_str, str(message))

    def run(self) -> None:
        if self._abort_event.is_set():
            return
        try:
            scan_mode = str(self._params.scan_mode)
            if scan_mode in (AHD_SCAN_MODE_DEEP, AHD_SCAN_MODE_DEEP_FULL):
                result = self._detector.predict_deep_scan(
                    raw_data=self._raw_data,
                    identity=self.identity,
                    params=self._params,
                    demosaiced_rgb=self._demosaiced_rgb,
                    is_cfa_mosaic=self._is_cfa_mosaic,
                    cfa_pattern_str=self._cfa_pattern_str,
                    full_grid=(scan_mode == AHD_SCAN_MODE_DEEP_FULL),
                    stage_callback=self._emit_progress,
                    abort_check=self._abort_event.is_set,
                )
            else:
                prepared = prepare_ahd_bgr_input(
                    self._raw_data,
                    demosaiced_rgb=self._demosaiced_rgb,
                    is_cfa_mosaic=self._is_cfa_mosaic,
                    cfa_pattern_str=self._cfa_pattern_str,
                    target_imgsz=self._params.imgsz,
                    preprocessing_mode=self._params.preprocessing_mode,
                    color_variant=self._params.color_variant,
                    orientation_deg=self._params.orientation_deg,
                )
                if self._abort_event.is_set():
                    return
                result = self._detector.predict(
                    prepared=prepared,
                    identity=self.identity,
                    params=self._params,
                )
            if self._abort_event.is_set():
                return
            self.inference_finished.emit(self.cache_key_str, self.cache_key, result)
        except Exception as exc:
            if not self._abort_event.is_set():
                self.inference_failed.emit(self.cache_key_str, str(exc) or exc.__class__.__name__)
