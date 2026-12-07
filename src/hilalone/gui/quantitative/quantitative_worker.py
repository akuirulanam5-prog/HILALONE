"""Worker thread asinkron untuk menjalankan Phase 1, Phase 2, dan Phase 3 tanpa memblokir GUI."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from PySide6.QtCore import QThread, Signal

from hilalone.quantitative.data_source import QuantitativeSourceSnapshot
from hilalone.quantitative.phase1 import PhotometricConfig, PhotometricResult, run_photometric_analysis
from hilalone.quantitative.phase2 import Phase2Config, Phase2Result, run_phase2_analysis
from hilalone.quantitative.phase3 import Phase3Config, Phase3Result, run_phase3_from_phase2
from hilalone.quantitative.roi import RoiRegion


@dataclass
class QuantitativeBundle:
    """Bundel hasil terintegrasi dari satu siklus eksekusi worker."""

    request_id: int
    run_scope: str  # "ALL" | "PHASE1" | "PHASE2" | "PHASE3"
    phase1: PhotometricResult | None = None
    phase2: Phase2Result | None = None
    phase3: Phase3Result | None = None


class QuantitativeAnalysisWorker(QThread):
    """Menjalankan perhitungan kuantitatif ilmiah di background thread."""

    finished_bundle = Signal(object)  # QuantitativeBundle
    failed = Signal(int, str)  # request_id, error_message

    def __init__(
        self,
        *,
        request_id: int,
        run_scope: str,
        snapshot: QuantitativeSourceSnapshot,
        signal_roi: RoiRegion | None,
        background_rois: list[RoiRegion],
        manual_mask: np.ndarray | None,
        p1_config: PhotometricConfig,
        p2_config: Phase2Config,
        p3_config: Phase3Config,
        existing_p1: PhotometricResult | None = None,
        existing_p2: Phase2Result | None = None,
        parent: Any | None = None,
    ) -> None:
        super().__init__(parent)
        self._request_id = int(request_id)
        self._scope = str(run_scope).upper()
        self._snapshot = snapshot
        self._signal_roi = signal_roi
        self._background_rois = list(background_rois)
        self._manual_mask = manual_mask.copy() if manual_mask is not None else None
        self._p1_cfg = p1_config
        self._p2_cfg = p2_config
        self._p3_cfg = p3_config
        self._existing_p1 = existing_p1
        self._existing_p2 = existing_p2

    def run(self) -> None:
        try:
            p1_res = self._existing_p1
            p2_res = self._existing_p2
            p3_res: Phase3Result | None = None

            if self._scope in ("ALL", "PHASE1"):
                p1_res = run_photometric_analysis(
                    self._snapshot,
                    self._signal_roi,
                    self._background_rois,
                    self._p1_cfg,
                )

            if self._scope in ("ALL", "PHASE2"):
                working_roi_mask = (
                    self._signal_roi.to_mask(self._snapshot.height, self._snapshot.width)
                    if (self._signal_roi is not None and self._signal_roi.enabled)
                    else None
                )
                bg_lvl = p1_res.background_level_used if p1_res is not None else None
                bg_sig = p1_res.background_noise_used if p1_res is not None else None
                p2_res = run_phase2_analysis(
                    self._snapshot,
                    config=self._p2_cfg,
                    working_roi_mask=working_roi_mask,
                    manual_mask=self._manual_mask,
                    bg_level=bg_lvl,
                    bg_sigma=bg_sig,
                )

            if self._scope in ("ALL", "PHASE3") and p2_res is not None:
                p3_res = run_phase3_from_phase2(p2_res, config=self._p3_cfg)

            self.finished_bundle.emit(
                QuantitativeBundle(
                    request_id=self._request_id,
                    run_scope=self._scope,
                    phase1=p1_res,
                    phase2=p2_res,
                    phase3=p3_res,
                )
            )
        except Exception as exc:
            self.failed.emit(self._request_id, f"Galat perhitungan Quantitative Hilal Analysis: {exc}")
