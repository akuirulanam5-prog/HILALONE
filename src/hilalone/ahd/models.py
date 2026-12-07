"""Model data untuk fitur Automatic Hilal Detection (AHD) ALPHA HILALONE."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import json
import os
from pathlib import Path


AHD_DEFAULT_IMGSZ = 768
AHD_DEFAULT_CONF = 0.294
AHD_DEFAULT_IOU = 0.45
AHD_DIAGNOSTIC_CONF_FLOOR = 0.01
AHD_MAX_DIAGNOSTIC_CANDIDATES = 64
AHD_PREPROC_AREA_LETTERBOX = "area_letterbox"
AHD_PREPROC_DIRECT_LINEAR = "direct_linear"
AHD_DEFAULT_PREPROCESSING_MODE = AHD_PREPROC_AREA_LETTERBOX
AHD_SCAN_MODE_STANDARD = "standard"
AHD_SCAN_MODE_DEEP = "deep"
AHD_SCAN_MODE_DEEP_FULL = "deep_full"
AHD_DEFAULT_SCAN_MODE = AHD_SCAN_MODE_STANDARD
AHD_SCAN_MODE_PRESETS: tuple[tuple[str, str], ...] = (
    (AHD_SCAN_MODE_STANDARD, "Standard Scan (Cepat — 1 pass)"),
    (AHD_SCAN_MODE_DEEP, "Deep Scan (Multi-View TTA — Adaptif)"),
)
AHD_COLOR_ORIGINAL = "original"
AHD_COLOR_LUMINANCE = "luminance"
AHD_ORIENTATIONS: tuple[int, ...] = (0, 90, 180, 270)
AHD_DEEP_SCAN_SCALES: tuple[int, ...] = (640, 768)
AHD_CONFIDENCE_PRESETS: tuple[tuple[float, str], ...] = (
    (0.15, "0.15 — High Sensitivity"),
    (0.20, "0.20 — Sensitive"),
    (0.294, "0.294 — Balanced (Default)"),
    (0.45, "0.45 — Strict"),
)
AHD_MODEL_EXPERIMENT = "hilal_yolo11n_exp3"
AHD_MODEL_NAME = "YOLO11n Hilal Experiment 3 (hilal_yolo11n_exp3/best.pt)"
AHD_DEFAULT_MODEL_REL_PATH = Path("04_RESULTS") / "hilal_yolo11n_exp3" / "weights" / "best.pt"
AHD_FALLBACK_MODEL_REL_PATH = Path("04_RESULTS") / "hilal_yolo11n_exp2" / "weights" / "best.pt"
AHD_LEGACY_EXP1_MODEL_REL_PATH = Path("04_RESULTS") / "hilal_yolo11n_exp1" / "weights" / "best.pt"
AHD_DEFAULT_METADATA_REL_PATH = Path("04_RESULTS") / "hilal_yolo11n_exp3" / "model_metadata.json"
AHD_ENV_MODEL_PATH = "HILALONE_AHD_MODEL_PATH"
AHD_ENV_IMGSZ = "HILALONE_AHD_IMGSZ"
AHD_ENV_CONF = "HILALONE_AHD_CONF"
AHD_ENV_IOU = "HILALONE_AHD_IOU"
AHD_ENV_PREPROCESSING_MODE = "HILALONE_AHD_PREPROCESSING_MODE"
AHD_ENV_SCAN_MODE = "HILALONE_AHD_SCAN_MODE"
AHD_TOOLTIP_TEXT = (
    "Automatic Hilal Detection (ALPHA — YOLO11n Exp 3) — tampilkan atau sembunyikan hasil deteksi AI pada citra aktif."
)
AHD_ALPHA_DISCLAIMER = (
    "Fitur ini menggunakan model AI untuk memprediksi kandidat objek hilal. "
    "Confidence merupakan skor model (default 0.294 mengikuti puncak F1 validasi, bukan jaminan optimal untuk semua kondisi), "
    "bukan probabilitas astronomis bahwa hilal benar-benar terlihat. "
    "Hasil harus diverifikasi manusia."
)


class AhdStatus(str, Enum):
    """Status tombol dan siklus hidup overlay AHD pada MainWindow."""

    OFF = "OFF"
    ON = "ON"
    PROCESSING = "PROCESSING"
    ERROR = "ERROR"


@dataclass(frozen=True)
class AhdInferenceParams:
    """Parameter inferensi YOLO11n untuk AHD ALPHA (Standard Scan maupun Deep Scan TTA)."""

    imgsz: int = AHD_DEFAULT_IMGSZ
    conf: float = AHD_DEFAULT_CONF
    iou: float = AHD_DEFAULT_IOU
    preprocessing_mode: str = AHD_DEFAULT_PREPROCESSING_MODE
    diagnostic_conf: float = AHD_DIAGNOSTIC_CONF_FLOOR
    scan_mode: str = AHD_DEFAULT_SCAN_MODE
    color_variant: str = AHD_COLOR_ORIGINAL
    orientation_deg: int = 0


def load_default_ahd_params(metadata_path: str | Path | None = None) -> AhdInferenceParams:
    """Memuat parameter inferensi AHD dari ``model_metadata.json`` atau env override tanpa mengubah kode."""
    imgsz = AHD_DEFAULT_IMGSZ
    conf = AHD_DEFAULT_CONF
    iou = AHD_DEFAULT_IOU
    preproc_mode = AHD_DEFAULT_PREPROCESSING_MODE
    scan_mode = AHD_DEFAULT_SCAN_MODE

    meta_file: Path | None = None
    if metadata_path is not None:
        meta_file = Path(metadata_path)
    else:
        try:
            from hilalone.gui.resources import get_resource_path

            meta_file = get_resource_path(AHD_DEFAULT_METADATA_REL_PATH)
        except Exception:
            meta_file = AHD_DEFAULT_METADATA_REL_PATH

    if meta_file is not None and meta_file.is_file():
        try:
            raw = json.loads(meta_file.read_text(encoding="utf-8"))
            cfg = raw.get("inference_config", {}) if isinstance(raw, dict) else {}
            if isinstance(cfg, dict):
                if isinstance(cfg.get("imgsz"), (int, float)) and int(cfg["imgsz"]) > 0:
                    imgsz = int(cfg["imgsz"])
                if isinstance(cfg.get("conf"), (int, float)) and 0.0 < float(cfg["conf"]) <= 1.0:
                    conf = float(cfg["conf"])
                if isinstance(cfg.get("iou"), (int, float)) and 0.0 < float(cfg["iou"]) <= 1.0:
                    iou = float(cfg["iou"])
                if str(cfg.get("preprocessing_mode", "")).strip() in (
                    AHD_PREPROC_AREA_LETTERBOX,
                    AHD_PREPROC_DIRECT_LINEAR,
                ):
                    preproc_mode = str(cfg["preprocessing_mode"]).strip()
                if str(cfg.get("scan_mode", "")).strip() in (
                    AHD_SCAN_MODE_STANDARD,
                    AHD_SCAN_MODE_DEEP,
                    AHD_SCAN_MODE_DEEP_FULL,
                ):
                    scan_mode = str(cfg["scan_mode"]).strip()
        except Exception:
            pass

    # Override opsional melalui environment variable agar konfigurasi mudah diubah tanpa edit kode
    env_imgsz = os.environ.get(AHD_ENV_IMGSZ, "").strip()
    if env_imgsz:
        try:
            parsed_imgsz = int(env_imgsz)
            if parsed_imgsz > 0:
                imgsz = parsed_imgsz
        except ValueError:
            pass

    env_conf = os.environ.get(AHD_ENV_CONF, "").strip()
    if env_conf:
        try:
            parsed_conf = float(env_conf)
            if 0.0 < parsed_conf <= 1.0:
                conf = parsed_conf
        except ValueError:
            pass

    env_iou = os.environ.get(AHD_ENV_IOU, "").strip()
    if env_iou:
        try:
            parsed_iou = float(env_iou)
            if 0.0 < parsed_iou <= 1.0:
                iou = parsed_iou
        except ValueError:
            pass

    env_preproc = os.environ.get(AHD_ENV_PREPROCESSING_MODE, "").strip()
    if env_preproc in (AHD_PREPROC_AREA_LETTERBOX, AHD_PREPROC_DIRECT_LINEAR):
        preproc_mode = env_preproc

    env_scan = os.environ.get(AHD_ENV_SCAN_MODE, "").strip()
    if env_scan in (AHD_SCAN_MODE_STANDARD, AHD_SCAN_MODE_DEEP, AHD_SCAN_MODE_DEEP_FULL):
        scan_mode = env_scan

    return AhdInferenceParams(
        imgsz=imgsz,
        conf=conf,
        iou=iou,
        preprocessing_mode=preproc_mode,
        diagnostic_conf=AHD_DIAGNOSTIC_CONF_FLOOR,
        scan_mode=scan_mode,
        color_variant=AHD_COLOR_ORIGINAL,
        orientation_deg=0,
    )


@dataclass(frozen=True)
class AhdImageIdentity:
    """Identitas lengkap citra/frame aktif beserta revisi dan orientasinya."""

    source_kind: str  # "FILE", "SEQUENCE_FRAME", "VIDEO_FRAME", "SER_FRAME", "MEMORY_DERIVED"
    normalized_path: str | None
    file_size: int | None
    file_mtime_ns: int | None
    frame_index: int | None
    width: int
    height: int
    revision_id: str  # Mis. ORIGINAL, STACKED, BACKGROUND_CORRECTED, ENHANCED, FINAL_DISPLAY, CURVED
    revision_counter: int = 0
    orientation_token: tuple[int, bool, bool] = (0, False, False)

    @property
    def source_file_identity(self) -> str:
        """Representasi ringkas identitas berkas atau memori tanpa hanya mengandalkan filename."""
        if self.normalized_path:
            sz = self.file_size if self.file_size is not None else -1
            mt = self.file_mtime_ns if self.file_mtime_ns is not None else -1
            return f"{self.normalized_path}|size={sz}|mtime={mt}"
        return f"MEMORY|{self.revision_id}|rev={self.revision_counter}"

    @property
    def image_identity(self) -> str:
        """Identitas unik citra termasuk indeks frame, dimensi, revisi, dan orientasi."""
        fidx = self.frame_index if self.frame_index is not None else -1
        rot, fh, fv = self.orientation_token
        return (
            f"{self.source_kind}|{self.source_file_identity}|frame={fidx}|"
            f"{self.width}x{self.height}|{self.revision_id}#{self.revision_counter}|"
            f"d4=({rot},{int(fh)},{int(fv)})"
        )


@dataclass(frozen=True)
class AhdDetectionBox:
    """Satu kotak deteksi hasil AHD dalam koordinat piksel citra aktif (raw confidence YOLO utuh)."""

    x1: float
    y1: float
    x2: float
    y2: float
    class_id: int
    label: str
    confidence: float
    support_count: int = 1
    best_orientation_deg: int = 0
    best_imgsz: int = AHD_DEFAULT_IMGSZ
    best_color_variant: str = AHD_COLOR_ORIGINAL
    supporting_views: tuple[str, ...] = field(default_factory=tuple)
    raw_model_xyxy: tuple[float, float, float, float] | None = None
    rotated_xyxy: tuple[float, float, float, float] | None = None
    was_clipped: bool = False
    source_dimensions: tuple[int, int] | None = None
    fusion_iou: float | None = None

    @property
    def x(self) -> float:
        return float(self.x1)

    @property
    def y(self) -> float:
        return float(self.y1)

    @property
    def width(self) -> float:
        return max(0.0, float(self.x2) - float(self.x1))

    @property
    def height(self) -> float:
        return max(0.0, float(self.y2) - float(self.y1))

    def formatted_label(self) -> str:
        """Mengembalikan teks label standar, mis. ``Hilal 87.4%`` (menjaga skor raw YOLO)."""
        pct = float(self.confidence) * 100.0
        return f"{self.label} {pct:.1f}%"

    def rotated_cw(self, old_height: int) -> "AhdDetectionBox":
        """Memetakan kotak saat citra diputar 90° searah jarum jam."""
        nx1 = max(0.0, float(old_height) - float(self.y2))
        nx2 = max(0.0, float(old_height) - float(self.y1))
        ny1 = float(self.x1)
        ny2 = float(self.x2)
        return AhdDetectionBox(
            x1=min(nx1, nx2),
            y1=min(ny1, ny2),
            x2=max(nx1, nx2),
            y2=max(ny1, ny2),
            class_id=self.class_id,
            label=self.label,
            confidence=self.confidence,
            support_count=self.support_count,
            best_orientation_deg=self.best_orientation_deg,
            best_imgsz=self.best_imgsz,
            best_color_variant=self.best_color_variant,
            supporting_views=self.supporting_views,
        )

    def rotated_ccw(self, old_width: int) -> "AhdDetectionBox":
        """Memetakan kotak saat citra diputar 90° berlawanan arah jarum jam."""
        nx1 = float(self.y1)
        nx2 = float(self.y2)
        ny1 = max(0.0, float(old_width) - float(self.x2))
        ny2 = max(0.0, float(old_width) - float(self.x1))
        return AhdDetectionBox(
            x1=min(nx1, nx2),
            y1=min(ny1, ny2),
            x2=max(nx1, nx2),
            y2=max(ny1, ny2),
            class_id=self.class_id,
            label=self.label,
            confidence=self.confidence,
            support_count=self.support_count,
            best_orientation_deg=self.best_orientation_deg,
            best_imgsz=self.best_imgsz,
            best_color_variant=self.best_color_variant,
            supporting_views=self.supporting_views,
        )

    def flipped_horizontal(self, width: int) -> "AhdDetectionBox":
        """Memetakan kotak saat citra dibalik horizontal (mirror kiri-kanan)."""
        nx1 = max(0.0, float(width) - float(self.x2))
        nx2 = max(0.0, float(width) - float(self.x1))
        return AhdDetectionBox(
            x1=min(nx1, nx2),
            y1=self.y1,
            x2=max(nx1, nx2),
            y2=self.y2,
            class_id=self.class_id,
            label=self.label,
            confidence=self.confidence,
            support_count=self.support_count,
            best_orientation_deg=self.best_orientation_deg,
            best_imgsz=self.best_imgsz,
            best_color_variant=self.best_color_variant,
            supporting_views=self.supporting_views,
        )

    def flipped_vertical(self, height: int) -> "AhdDetectionBox":
        """Memetakan kotak saat citra dibalik vertikal (mirror atas-bawah)."""
        ny1 = max(0.0, float(height) - float(self.y2))
        ny2 = max(0.0, float(height) - float(self.y1))
        return AhdDetectionBox(
            x1=self.x1,
            y1=min(ny1, ny2),
            x2=self.x2,
            y2=max(ny1, ny2),
            class_id=self.class_id,
            label=self.label,
            confidence=self.confidence,
            support_count=self.support_count,
            best_orientation_deg=self.best_orientation_deg,
            best_imgsz=self.best_imgsz,
            best_color_variant=self.best_color_variant,
            supporting_views=self.supporting_views,
        )


@dataclass(frozen=True)
class AhdViewAuditRecord:
    """Catatan audit lengkap satu view/variasi pada Standard Scan maupun Deep Scan TTA."""

    view_id: str
    stage: int
    color_variant: str
    orientation_deg: int
    imgsz: int
    interpolation: str
    raw_candidate_count: int
    max_confidence: float | None
    duration_ms: float
    boxes: tuple[AhdDetectionBox, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class AhdInferenceResult:
    """Hasil lengkap satu proses inferensi AHD (ringan di RAM, tanpa menyimpan gambar anotasi)."""

    image_identity: str
    source_file_identity: str
    frame_index: int | None
    dimensions: tuple[int, int]  # (width, height)
    revision_id: str
    model_id: str
    model_fingerprint: str
    params: AhdInferenceParams
    boxes: tuple[AhdDetectionBox, ...]
    inference_device: str
    inference_duration_s: float
    created_at_iso: str
    input_strategy: str = ""
    warnings: tuple[str, ...] = field(default_factory=tuple)
    preprocess_ms: float = 0.0
    inference_ms: float = 0.0
    postprocess_ms: float = 0.0
    diagnostic_boxes: tuple[AhdDetectionBox, ...] = field(default_factory=tuple)
    max_diagnostic_confidence: float | None = None
    diagnostic_conf_floor: float = AHD_DIAGNOSTIC_CONF_FLOOR
    preprocessing_mode: str = AHD_DEFAULT_PREPROCESSING_MODE
    interpolation_method: str = "NONE"
    resized_dimensions: tuple[int, int] | None = None
    target_dimensions: tuple[int, int] | None = None
    scale_ratio: float = 1.0
    padding: tuple[int, int, int, int] = (0, 0, 0, 0)  # (left, top, right, bottom)
    scan_mode: str = AHD_DEFAULT_SCAN_MODE
    views_executed: int = 1
    view_records: tuple[AhdViewAuditRecord, ...] = field(default_factory=tuple)
    nms_suppressed_count: int = 0
    best_orientation_deg: int | None = None
    best_imgsz: int | None = None
    best_color_variant: str | None = None
    diagnostic_status: str = "NO_CANDIDATE"  # "DETECTED", "REJECTED_BY_THRESHOLD", "NO_CANDIDATE"
    source_shape: tuple[int, ...] = ()
    source_dtype: str = ""
    source_min: float | None = None
    source_max: float | None = None
    channel_means: tuple[float, ...] = ()
    channel_order: str = "BGR"
    eff_scale_xy: tuple[float, float] = (1.0, 1.0)
    array_is_contiguous: bool = True
    has_alpha: bool = False
    model_path_str: str = ""

    @property
    def object_count(self) -> int:
        return len(self.boxes)

    @property
    def diagnostic_count(self) -> int:
        return len(self.diagnostic_boxes)
