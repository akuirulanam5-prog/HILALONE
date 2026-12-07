"""Engine deteksi YOLO11n (Ultralytics) untuk HILALONE AHD ALPHA.

Mendukung dua mode pemindaian berbasis bobot Experiment 2 yang sama:
  * Standard Scan (1-pass cepat, ``predict``)
  * Deep Scan Multi-View TTA adaptif 4-tahap atau full-grid 16-kombinasi (``predict_deep_scan``)

Menggunakan lazy loading agar ``torch`` dan ``ultralytics`` tidak memperlambat
startup aplikasi. Model hanya dimuat satu kali ke memori dan tetap tersimpan
selama aplikasi berjalan kecuali path atau file checkpoint berubah.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import threading
import time
from typing import Any, Callable

import numpy as np

from hilalone.ahd.input_adapter import AhdPreparedInput, prepare_ahd_bgr_input
from hilalone.ahd.models import (
    AHD_COLOR_LUMINANCE,
    AHD_COLOR_ORIGINAL,
    AHD_DEEP_SCAN_SCALES,
    AHD_DEFAULT_METADATA_REL_PATH,
    AHD_DEFAULT_MODEL_REL_PATH,
    AHD_DIAGNOSTIC_CONF_FLOOR,
    AHD_ENV_MODEL_PATH,
    AHD_FALLBACK_MODEL_REL_PATH,
    AHD_LEGACY_EXP1_MODEL_REL_PATH,
    AHD_MAX_DIAGNOSTIC_CANDIDATES,
    AHD_MODEL_NAME,
    AHD_ORIENTATIONS,
    AHD_SCAN_MODE_DEEP,
    AHD_SCAN_MODE_DEEP_FULL,
    AhdDetectionBox,
    AhdImageIdentity,
    AhdInferenceParams,
    AhdInferenceResult,
    AhdViewAuditRecord,
)
from hilalone.ahd.tta_fusion import fuse_tta_candidates
from hilalone.gui.resources import get_resource_path


class AhdModelError(RuntimeError):
    """Galat pemuatan checkpoint atau eksekusi inferensi model AHD."""


def resolve_ahd_model_path(custom_path: str | Path | None = None) -> Path:
    """Menentukan path absolut checkpoint model aktif (default: Eksperimen 2, dapat dioverride via env)."""
    if custom_path is not None:
        return Path(custom_path).resolve()
    env_override = os.environ.get(AHD_ENV_MODEL_PATH, "").strip()
    if env_override:
        p_env = Path(env_override)
        if not p_env.is_absolute():
            return get_resource_path(p_env).resolve()
        return p_env.resolve()
    return get_resource_path(AHD_DEFAULT_MODEL_REL_PATH).resolve()


def resolve_ahd_fallback_model_path() -> Path:
    """Mengembalikan path absolut model cadangan/rollback utama (Eksperimen 2)."""
    return get_resource_path(AHD_FALLBACK_MODEL_REL_PATH).resolve()


def resolve_ahd_legacy_exp1_model_path() -> Path:
    """Mengembalikan path absolut model arsip/rollback lama (Eksperimen 1)."""
    return get_resource_path(AHD_LEGACY_EXP1_MODEL_REL_PATH).resolve()


def load_ahd_model_metadata(metadata_path: str | Path | None = None) -> dict[str, Any]:
    """Membaca metadata performa dan konfigurasi model aktif dari ``model_metadata.json``."""
    target = (
        Path(metadata_path).resolve()
        if metadata_path is not None
        else get_resource_path(AHD_DEFAULT_METADATA_REL_PATH).resolve()
    )
    if not target.is_file():
        return {}
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def compute_model_sha256(model_path: str | Path) -> str:
    """Menghitung checksum SHA-256 lengkap untuk verifikasi integritas file bobot model."""
    p = Path(model_path).resolve()
    if not p.is_file():
        raise AhdModelError(f"Berkas model AHD ('{p}') tidak ditemukan untuk verifikasi SHA-256.")
    digest = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def compute_model_fingerprint(model_path: str | Path) -> str:
    """Menghitung fingerprint ringan checkpoint ``best.pt`` tanpa hashing seluruh bobot setiap klik."""
    p = Path(model_path).resolve()
    if not p.is_file():
        rel_hint = str(AHD_DEFAULT_MODEL_REL_PATH).replace("\\", "/")
        raise AhdModelError(
            f"Berkas model AHD ('{p}') tidak ditemukan. "
            f"Pastikan '{rel_hint}' tersedia atau atur {AHD_ENV_MODEL_PATH} ke checkpoint yang valid."
        )
    stat = p.stat()
    return f"{str(p).lower()}|size={stat.st_size}|mtime={stat.st_mtime_ns}"


def _format_detection_label(raw_name: str, class_id: int) -> str:
    """Menormalkan nama kelas model agar tampil rapi (mis. 'hilal' -> 'Hilal')."""
    cleaned = str(raw_name or "").strip()
    if not cleaned:
        return f"Kelas {class_id}"
    if cleaned.lower() == "hilal":
        return "Hilal"
    return cleaned[:1].upper() + cleaned[1:]


class AhdDetector:
    """Pengelola lazy-loaded YOLO11n Ultralytics untuk inferensi AHD (Standard & Deep Scan)."""

    def __init__(self, model_path: str | Path | None = None) -> None:
        self._custom_model_path = Path(model_path).resolve() if model_path is not None else None
        self._lock = threading.RLock()
        self._model: Any = None
        self._loaded_fingerprint: str | None = None
        self._loaded_path: Path | None = None
        self._model_load_count: int = 0

    @property
    def is_loaded(self) -> bool:
        with self._lock:
            return self._model is not None

    @property
    def model_load_count(self) -> int:
        with self._lock:
            return self._model_load_count

    @property
    def loaded_fingerprint(self) -> str | None:
        with self._lock:
            return self._loaded_fingerprint

    @property
    def active_model_path(self) -> Path:
        """Mengembalikan path absolut model yang saat ini ditetapkan sebagai model aktif."""
        with self._lock:
            return resolve_ahd_model_path(self._custom_model_path)

    @property
    def active_model_name(self) -> str:
        """Mengembalikan nama deskriptif model aktif berdasarkan checkpoint yang dipilih."""
        resolved = self.active_model_path
        default_exp3 = get_resource_path(AHD_DEFAULT_MODEL_REL_PATH).resolve()
        fallback_exp2 = resolve_ahd_fallback_model_path()
        legacy_exp1 = resolve_ahd_legacy_exp1_model_path()
        if resolved == default_exp3:
            return AHD_MODEL_NAME
        if resolved == fallback_exp2:
            return "YOLO11n Hilal Experiment 2 (hilal_yolo11n_exp2/best.pt — Rollback)"
        if resolved == legacy_exp1:
            return "YOLO11n Hilal Experiment 1 (hilal_yolo11n_exp1/best.pt — Legacy Rollback)"
        return f"YOLO11n Custom ({resolved.parent.parent.name}/{resolved.name})"

    def switch_model(self, new_model_path: str | Path | None) -> Path:
        """Mengganti checkpoint model aktif secara eksplisit tanpa menghapus berkas model lama."""
        with self._lock:
            target = resolve_ahd_model_path(new_model_path)
            if not target.is_file():
                raise AhdModelError(
                    f"Tidak dapat mengganti model AHD karena berkas target tidak ditemukan: '{target}'."
                )
            self._custom_model_path = Path(new_model_path).resolve() if new_model_path is not None else None
            # Reset instance model agar pemuatan berikutnya memakai bobot yang baru dipilih
            self._model = None
            self._loaded_fingerprint = None
            self._loaded_path = None
            return target

    def rollback_to_experiment_2(self) -> Path:
        """Mengembalikan model aktif ke Eksperimen 2 tanpa menghapus berkas Eksperimen 3."""
        exp2_path = resolve_ahd_fallback_model_path()
        return self.switch_model(exp2_path)

    def rollback_to_experiment_1(self) -> Path:
        """Mengembalikan model aktif ke Eksperimen 1 tanpa menghapus berkas Eksperimen 2/3."""
        exp1_path = resolve_ahd_legacy_exp1_model_path()
        return self.switch_model(exp1_path)

    def current_model_fingerprint(self) -> str:
        """Mengembalikan fingerprint model aktif dari disk (invalidasi cache otomatis bila file berubah)."""
        resolved = resolve_ahd_model_path(self._custom_model_path)
        return compute_model_fingerprint(resolved)

    def ensure_loaded(self) -> tuple[Any, str]:
        """Memuat model YOLO11n secara lazy satu kali saja (thread-safe)."""
        with self._lock:
            resolved = resolve_ahd_model_path(self._custom_model_path)
            fp = compute_model_fingerprint(resolved)
            if self._model is not None and self._loaded_fingerprint == fp:
                return self._model, fp

            try:
                # Pastikan matplotlib backend yang diimpor Ultralytics berjalan non-GUI di worker thread
                os.environ.setdefault("MPLBACKEND", "Agg")
                os.environ.setdefault("YOLO_VERBOSE", "False")
                from ultralytics import YOLO
            except Exception as exc:
                raise AhdModelError(
                    f"Pustaka Ultralytics / PyTorch untuk AHD gagal dimuat: {exc}"
                ) from exc

            try:
                model = YOLO(str(resolved), task="detect")
            except Exception as exc:
                raise AhdModelError(
                    f"Gagal memuat checkpoint model AHD dari '{resolved}': {exc}"
                ) from exc

            self._model = model
            self._loaded_fingerprint = fp
            self._loaded_path = resolved
            self._model_load_count += 1
            return model, fp

    @staticmethod
    def _select_device() -> str:
        """Memilih CUDA bila tersedia dan kompatibel, fallback aman ke CPU."""
        try:
            import torch

            if torch.cuda.is_available() and torch.cuda.device_count() > 0:
                return "cuda"
        except Exception:
            pass
        return "cpu"

    def _run_single_view(
        self,
        *,
        model: Any,
        prepared: AhdPreparedInput,
        imgsz: int,
        diag_floor: float,
        iou: float,
        target_device: str,
        view_id: str,
        stage: int,
    ) -> tuple[AhdViewAuditRecord, str, list[str], float, float, float]:
        """Menjalankan 1 pass YOLO11n pada satu ``AhdPreparedInput`` dan memetakan koordinat balik."""
        warnings: list[str] = []
        used_device = target_device
        t0 = time.perf_counter()
        try:
            results = model.predict(
                source=prepared.bgr_u8,
                imgsz=int(imgsz),
                conf=float(diag_floor),
                iou=float(iou),
                device=target_device,
                verbose=False,
            )
        except Exception as exc:
            if target_device != "cpu":
                warnings.append(
                    f"Perangkat CUDA tidak kompatibel atau gagal ({exc}); beralih ke CPU."
                )
                used_device = "cpu"
                try:
                    results = model.predict(
                        source=prepared.bgr_u8,
                        imgsz=int(imgsz),
                        conf=float(diag_floor),
                        iou=float(iou),
                        device="cpu",
                        verbose=False,
                    )
                except Exception as cpu_exc:
                    raise AhdModelError(
                        f"Inferensi AHD gagal pada CPU setelah fallback dari CUDA: {cpu_exc}"
                    ) from cpu_exc
            else:
                raise AhdModelError(f"Inferensi AHD gagal: {exc}") from exc

        view_duration_ms = max(0.0, (time.perf_counter() - t0) * 1000.0)
        preprocess_ms = 0.0
        inference_ms = 0.0
        postprocess_ms = 0.0
        boxes_out: list[AhdDetectionBox] = []

        if results:
            res0 = results[0]
            speed_map = getattr(res0, "speed", None)
            if isinstance(speed_map, dict):
                preprocess_ms = float(speed_map.get("preprocess", 0.0) or 0.0)
                inference_ms = float(speed_map.get("inference", 0.0) or 0.0)
                postprocess_ms = float(speed_map.get("postprocess", 0.0) or 0.0)
            names_map = getattr(res0, "names", None) or getattr(model, "names", None) or {0: "Hilal"}
            raw_boxes = getattr(res0, "boxes", None)
            if raw_boxes is not None and getattr(raw_boxes, "xyxy", None) is not None:
                xyxy_arr = raw_boxes.xyxy.detach().cpu().numpy()
                conf_arr = raw_boxes.conf.detach().cpu().numpy()
                cls_arr = raw_boxes.cls.detach().cpu().numpy()

                for i in range(len(xyxy_arr)):
                    raw_xyxy = (
                        float(xyxy_arr[i, 0]),
                        float(xyxy_arr[i, 1]),
                        float(xyxy_arr[i, 2]),
                        float(xyxy_arr[i, 3]),
                    )
                    (x1, y1, x2, y2), rot_xyxy, was_clipped = prepared.map_box_to_original_detailed(
                        raw_xyxy[0],
                        raw_xyxy[1],
                        raw_xyxy[2],
                        raw_xyxy[3],
                    )
                    if x2 <= x1 or y2 <= y1:
                        continue
                    cid = int(cls_arr[i])
                    if isinstance(names_map, dict):
                        raw_label = str(names_map.get(cid, f"Kelas {cid}"))
                    elif isinstance(names_map, (list, tuple)) and 0 <= cid < len(names_map):
                        raw_label = str(names_map[cid])
                    else:
                        raw_label = f"Kelas {cid}"
                    boxes_out.append(
                        AhdDetectionBox(
                            x1=x1,
                            y1=y1,
                            x2=x2,
                            y2=y2,
                            class_id=cid,
                            label=_format_detection_label(raw_label, cid),
                            confidence=float(conf_arr[i]),
                            support_count=1,
                            best_orientation_deg=int(prepared.orientation_deg),
                            best_imgsz=int(imgsz),
                            best_color_variant=str(prepared.color_variant),
                            supporting_views=(view_id,),
                            raw_model_xyxy=raw_xyxy,
                            rotated_xyxy=rot_xyxy,
                            was_clipped=was_clipped,
                            source_dimensions=(prepared.width, prepared.height),
                            fusion_iou=1.0,
                        )
                    )

        boxes_out.sort(key=lambda b: b.confidence, reverse=True)
        if len(boxes_out) > AHD_MAX_DIAGNOSTIC_CANDIDATES:
            boxes_out = boxes_out[:AHD_MAX_DIAGNOSTIC_CANDIDATES]

        record = AhdViewAuditRecord(
            view_id=view_id,
            stage=int(stage),
            color_variant=str(prepared.color_variant),
            orientation_deg=int(prepared.orientation_deg),
            imgsz=int(imgsz),
            interpolation=str(prepared.interpolation_method),
            raw_candidate_count=len(boxes_out),
            max_confidence=boxes_out[0].confidence if boxes_out else None,
            duration_ms=view_duration_ms,
            boxes=tuple(boxes_out),
        )
        return record, used_device, warnings, preprocess_ms, inference_ms, postprocess_ms

    def predict(
        self,
        prepared: AhdPreparedInput,
        identity: AhdImageIdentity,
        params: AhdInferenceParams | None = None,
    ) -> AhdInferenceResult:
        """Menjalankan Standard Scan (1-pass cepat) dengan diagnostic floor & audit telemetri lengkap."""
        cfg = params or AhdInferenceParams()
        model, fp = self.ensure_loaded()
        target_device = self._select_device()
        warnings = list(prepared.warnings)
        diag_floor = max(1e-4, min(float(cfg.conf), float(cfg.diagnostic_conf or AHD_DIAGNOSTIC_CONF_FLOOR)))

        t0 = time.perf_counter()
        view_id = f"{prepared.color_variant}_rot{int(prepared.orientation_deg)}_sz{int(cfg.imgsz)}"
        rec, used_device, run_warnings, pre_ms, inf_ms, post_ms = self._run_single_view(
            model=model,
            prepared=prepared,
            imgsz=int(cfg.imgsz),
            diag_floor=diag_floor,
            iou=float(cfg.iou),
            target_device=target_device,
            view_id=view_id,
            stage=1,
        )
        warnings.extend(run_warnings)
        duration_s = max(0.0, time.perf_counter() - t0)

        diag_boxes = rec.boxes
        display_boxes = tuple(b for b in diag_boxes if b.confidence >= float(cfg.conf))
        max_diag_conf = diag_boxes[0].confidence if diag_boxes else None
        if display_boxes:
            diag_status = "DETECTED"
        elif diag_boxes:
            diag_status = "REJECTED_BY_THRESHOLD"
        else:
            diag_status = "NO_CANDIDATE"

        return AhdInferenceResult(
            image_identity=identity.image_identity,
            source_file_identity=identity.source_file_identity,
            frame_index=identity.frame_index,
            dimensions=(prepared.width, prepared.height),
            revision_id=identity.revision_id,
            model_id=self.active_model_name,
            model_fingerprint=fp,
            params=cfg,
            boxes=display_boxes,
            inference_device=used_device,
            inference_duration_s=duration_s,
            created_at_iso=datetime.now(timezone.utc).isoformat(),
            input_strategy=prepared.strategy_note,
            warnings=tuple(warnings),
            preprocess_ms=pre_ms,
            inference_ms=inf_ms,
            postprocess_ms=post_ms,
            diagnostic_boxes=diag_boxes,
            max_diagnostic_confidence=max_diag_conf,
            diagnostic_conf_floor=diag_floor,
            preprocessing_mode=prepared.preprocessing_mode,
            interpolation_method=prepared.interpolation_method,
            resized_dimensions=(prepared.resized_width, prepared.resized_height),
            target_dimensions=(prepared.target_width, prepared.target_height),
            scale_ratio=prepared.scale_ratio,
            padding=(prepared.pad_left, prepared.pad_top, prepared.pad_right, prepared.pad_bottom),
            scan_mode=str(cfg.scan_mode),
            views_executed=1,
            view_records=(rec,),
            nms_suppressed_count=0,
            best_orientation_deg=int(prepared.orientation_deg) if diag_boxes else None,
            best_imgsz=int(cfg.imgsz) if diag_boxes else None,
            best_color_variant=str(prepared.color_variant) if diag_boxes else None,
            diagnostic_status=diag_status,
            source_shape=prepared.source_shape,
            source_dtype=prepared.source_dtype,
            source_min=prepared.source_min,
            source_max=prepared.source_max,
            channel_means=prepared.channel_means,
            channel_order=prepared.channel_order,
            eff_scale_xy=(prepared.eff_scale_x, prepared.eff_scale_y),
            array_is_contiguous=prepared.array_is_contiguous,
            has_alpha=prepared.has_alpha,
            model_path_str=str(self.active_model_path),
        )

    def predict_deep_scan(
        self,
        *,
        raw_data: np.ndarray,
        identity: AhdImageIdentity,
        params: AhdInferenceParams | None = None,
        demosaiced_rgb: np.ndarray | None = None,
        is_cfa_mosaic: bool = False,
        cfa_pattern_str: str | None = None,
        full_grid: bool = False,
        stage_callback: Callable[[str], None] | None = None,
        abort_check: Callable[[], bool] | None = None,
    ) -> AhdInferenceResult:
        """Menjalankan Deep Scan (Multi-View TTA) bertahap 4-tahap adaptif atau full-grid 16 kombinasi.

        Tahapan adaptif (``full_grid=False``):
          * Stage 1: Warna asli, 2 skala (640, 768), orientasi 0°. Berhenti cepat jika >= threshold.
          * Stage 2: Warna asli, orientasi 90° CW & 270° CCW pada skala terbaik Stage 1. Berhenti jika >= threshold.
          * Stage 3: Luminance (3-kanal), orientasi terbaik sejauh ini, skala 640 & 768. Berhenti jika >= threshold.
          * Stage 4: Sisa kombinasi (180° warna asli + sisa orientasi/skala warna asli & luminance).
                     Bila ``full_grid=True``, seluruh 16 kombinasi (2 warna × 4 orientasi × 2 skala) dieksekusi.
        """
        cfg = params or AhdInferenceParams(
            scan_mode=AHD_SCAN_MODE_DEEP_FULL if full_grid else AHD_SCAN_MODE_DEEP
        )
        effective_scan_mode = AHD_SCAN_MODE_DEEP_FULL if full_grid else AHD_SCAN_MODE_DEEP
        if cfg.scan_mode != effective_scan_mode:
            cfg = AhdInferenceParams(
                imgsz=cfg.imgsz,
                conf=cfg.conf,
                iou=cfg.iou,
                preprocessing_mode=cfg.preprocessing_mode,
                diagnostic_conf=cfg.diagnostic_conf,
                scan_mode=effective_scan_mode,
                color_variant=cfg.color_variant,
                orientation_deg=cfg.orientation_deg,
            )

        model, fp = self.ensure_loaded()
        target_device = self._select_device()
        diag_floor = max(1e-4, min(float(cfg.conf), float(cfg.diagnostic_conf or AHD_DIAGNOSTIC_CONF_FLOOR)))

        t0 = time.perf_counter()
        view_records: list[AhdViewAuditRecord] = []
        executed_keys: set[tuple[str, int, int]] = set()
        warnings_seen: list[str] = []
        used_device = target_device
        total_pre_ms = 0.0
        total_inf_ms = 0.0
        total_post_ms = 0.0
        base_prepared: AhdPreparedInput | None = None

        def _should_abort() -> bool:
            return bool(abort_check is not None and abort_check())

        def _has_hit() -> bool:
            thr = float(cfg.conf)
            return any(
                rec.max_confidence is not None and rec.max_confidence >= thr
                for rec in view_records
            )

        def _eval_view(stage: int, color_variant: str, orientation_deg: int, imgsz: int) -> AhdViewAuditRecord | None:
            nonlocal used_device, total_pre_ms, total_inf_ms, total_post_ms, base_prepared
            key = (str(color_variant), int(orientation_deg) % 360, int(imgsz))
            if key in executed_keys or _should_abort():
                return None
            executed_keys.add(key)

            prepared = prepare_ahd_bgr_input(
                raw_data,
                demosaiced_rgb=demosaiced_rgb,
                is_cfa_mosaic=is_cfa_mosaic,
                cfa_pattern_str=cfa_pattern_str,
                target_imgsz=int(imgsz),
                preprocessing_mode=cfg.preprocessing_mode,
                color_variant=color_variant,
                orientation_deg=orientation_deg,
            )
            if base_prepared is None and color_variant == AHD_COLOR_ORIGINAL and int(orientation_deg) == 0:
                base_prepared = prepared
            for w in prepared.warnings:
                if w not in warnings_seen:
                    warnings_seen.append(w)

            view_id = f"{color_variant}_rot{int(orientation_deg)}_sz{int(imgsz)}"
            rec, dev, run_warn, pre_ms, inf_ms, post_ms = self._run_single_view(
                model=model,
                prepared=prepared,
                imgsz=int(imgsz),
                diag_floor=diag_floor,
                iou=float(cfg.iou),
                target_device=used_device,
                view_id=view_id,
                stage=stage,
            )
            used_device = dev
            for w in run_warn:
                if w not in warnings_seen:
                    warnings_seen.append(w)
            total_pre_ms += pre_ms
            total_inf_ms += inf_ms
            total_post_ms += post_ms
            view_records.append(rec)
            return rec

        # --- Stage 1: Warna asli, 2 skala (640, 768), orientasi 0° ---
        if stage_callback is not None:
            stage_callback("Deep Scan Tahap 1/4: warna asli 0° (skala 640 & 768)...")
        stage1_scores: dict[int, float] = {}
        for sz in AHD_DEEP_SCAN_SCALES:
            if _should_abort():
                break
            rec = _eval_view(1, AHD_COLOR_ORIGINAL, 0, sz)
            if rec is not None and rec.max_confidence is not None:
                stage1_scores[sz] = rec.max_confidence

        # Tentukan skala terbaik dari Stage 1 (tie-break: 640 lebih cepat dan kuat untuk sabit lebar)
        if stage1_scores:
            best_stage1_imgsz = max(
                AHD_DEEP_SCAN_SCALES,
                key=lambda s: (stage1_scores.get(s, -1.0), 1 if s == 640 else 0),
            )
        else:
            best_stage1_imgsz = 640
        other_imgsz = 768 if best_stage1_imgsz == 640 else 640

        # --- Stage 2: Warna asli, orientasi 90° CW & 270° CCW ---
        if not _should_abort() and (full_grid or not _has_hit()):
            if stage_callback is not None:
                stage_callback(
                    f"Deep Scan Tahap 2/4: warna asli rotasi 90° & 270° (skala {best_stage1_imgsz})..."
                )
            for deg in (90, 270):
                if _should_abort():
                    break
                _eval_view(2, AHD_COLOR_ORIGINAL, deg, best_stage1_imgsz)

        # --- Stage 3: Luminance (3-kanal), orientasi terbaik sejauh ini, skala 640 & 768 ---
        if not _should_abort() and (full_grid or not _has_hit()):
            best_orient = 0
            best_orient_score = -1.0
            for rec in view_records:
                sc = rec.max_confidence if rec.max_confidence is not None else -1.0
                if sc > best_orient_score:
                    best_orient_score = sc
                    best_orient = rec.orientation_deg
            if stage_callback is not None:
                stage_callback(
                    f"Deep Scan Tahap 3/4: luminance rotasi {best_orient}° (skala 640 & 768)..."
                )
            for sz in AHD_DEEP_SCAN_SCALES:
                if _should_abort():
                    break
                _eval_view(3, AHD_COLOR_LUMINANCE, best_orient, sz)

        # --- Stage 4: Sisa kombinasi (180° warna asli + sisa orientasi/skala & luminance) ---
        if not _should_abort() and (full_grid or not _has_hit()):
            if stage_callback is not None:
                stage_callback(
                    "Deep Scan Tahap 4/4: evaluasi penuh sisa orientasi & luminance..."
                    if full_grid
                    else "Deep Scan Tahap 4/4: memeriksa rotasi 180° & variasi luminance tersisa..."
                )
            # Kelompok 4a: warna asli 180° (skala terbaik) + sisa skala pada 90°/270°/180°
            stage4_orig_plan: list[tuple[str, int, int]] = [
                (AHD_COLOR_ORIGINAL, 180, best_stage1_imgsz),
                (AHD_COLOR_ORIGINAL, 90, other_imgsz),
                (AHD_COLOR_ORIGINAL, 270, other_imgsz),
                (AHD_COLOR_ORIGINAL, 180, other_imgsz),
            ]
            for color_v, deg, sz in stage4_orig_plan:
                if _should_abort():
                    break
                _eval_view(4, color_v, deg, sz)
                if not full_grid and _has_hit():
                    break

            # Kelompok 4b: sisa variasi luminance pada seluruh orientasi & kedua skala
            if not _should_abort() and (full_grid or not _has_hit()):
                for deg in (90, 270, 0, 180):
                    if _should_abort():
                        break
                    for sz in (best_stage1_imgsz, other_imgsz):
                        if _should_abort():
                            break
                        _eval_view(4, AHD_COLOR_LUMINANCE, deg, sz)
                    if not full_grid and _has_hit():
                        break

        # Jika tidak ada satupun view (misal di-abort segera), kembalikan hasil kosong aman
        if base_prepared is None:
            base_prepared = prepare_ahd_bgr_input(
                raw_data,
                demosaiced_rgb=demosaiced_rgb,
                is_cfa_mosaic=is_cfa_mosaic,
                cfa_pattern_str=cfa_pattern_str,
                target_imgsz=int(cfg.imgsz),
                preprocessing_mode=cfg.preprocessing_mode,
                color_variant=AHD_COLOR_ORIGINAL,
                orientation_deg=0,
            )

        fusion = fuse_tta_candidates(
            view_records,
            iou_threshold=float(cfg.iou),
            display_conf=float(cfg.conf),
            max_diagnostic=AHD_MAX_DIAGNOSTIC_CANDIDATES,
        )
        duration_s = max(0.0, time.perf_counter() - t0)

        return AhdInferenceResult(
            image_identity=identity.image_identity,
            source_file_identity=identity.source_file_identity,
            frame_index=identity.frame_index,
            dimensions=(base_prepared.width, base_prepared.height),
            revision_id=identity.revision_id,
            model_id=self.active_model_name,
            model_fingerprint=fp,
            params=cfg,
            boxes=fusion.display_boxes,
            inference_device=used_device,
            inference_duration_s=duration_s,
            created_at_iso=datetime.now(timezone.utc).isoformat(),
            input_strategy=base_prepared.strategy_note,
            warnings=tuple(warnings_seen),
            preprocess_ms=total_pre_ms,
            inference_ms=total_inf_ms,
            postprocess_ms=total_post_ms,
            diagnostic_boxes=fusion.diagnostic_boxes,
            max_diagnostic_confidence=fusion.max_raw_confidence,
            diagnostic_conf_floor=diag_floor,
            preprocessing_mode=base_prepared.preprocessing_mode,
            interpolation_method=base_prepared.interpolation_method,
            resized_dimensions=(base_prepared.resized_width, base_prepared.resized_height),
            target_dimensions=(base_prepared.target_width, base_prepared.target_height),
            scale_ratio=base_prepared.scale_ratio,
            padding=(
                base_prepared.pad_left,
                base_prepared.pad_top,
                base_prepared.pad_right,
                base_prepared.pad_bottom,
            ),
            scan_mode=effective_scan_mode,
            views_executed=len(view_records),
            view_records=tuple(view_records),
            nms_suppressed_count=fusion.nms_suppressed_count,
            best_orientation_deg=fusion.best_orientation_deg,
            best_imgsz=fusion.best_imgsz,
            best_color_variant=fusion.best_color_variant,
            diagnostic_status=fusion.diagnostic_status,
            source_shape=base_prepared.source_shape,
            source_dtype=base_prepared.source_dtype,
            source_min=base_prepared.source_min,
            source_max=base_prepared.source_max,
            channel_means=base_prepared.channel_means,
            channel_order=base_prepared.channel_order,
            eff_scale_xy=(base_prepared.eff_scale_x, base_prepared.eff_scale_y),
            array_is_contiguous=base_prepared.array_is_contiguous,
            has_alpha=base_prepared.has_alpha,
            model_path_str=str(self.active_model_path),
        )


_SHARED_DETECTOR_LOCK = threading.Lock()
_SHARED_DETECTOR: AhdDetector | None = None


def get_shared_ahd_detector() -> AhdDetector:
    """Mengembalikan singleton ``AhdDetector`` agar checkpoint hanya dimuat satu kali per sesi."""
    global _SHARED_DETECTOR
    with _SHARED_DETECTOR_LOCK:
        if _SHARED_DETECTOR is None:
            _SHARED_DETECTOR = AhdDetector()
        return _SHARED_DETECTOR
