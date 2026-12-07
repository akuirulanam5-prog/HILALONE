"""Model data event, level, modul, palet warna, dan ringkasan sesi untuk HILALONE Scientific Processing Log.

Prinsip:
    "Enhance the Signal, Never Invent the Signal."

Seluruh event pencatatan tidak pernah mengarang parameter atau metadata yang tidak tersedia,
membedakan dengan tegas timestamp kejadian, waktu observasi metadata citra, dan durasi
pemrosesan (diukur menggunakan monotonic timer).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class LogLevel(str, Enum):
    """Kategori tingkat/jenis pesan pada HILALONE Scientific Processing Log."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    SUCCESS = "SUCCESS"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"
    PROGRESS = "PROGRESS"
    SECTION = "SECTION"
    CANCELLED = "CANCELLED"
    SKIPPED = "SKIPPED"


class LogEventType(str, Enum):
    """Jenis semantik event pencatatan untuk pemfilteran, pewarnaan, dan serialisasi JSONL."""

    DEBUG = "DEBUG"
    MESSAGE = "MESSAGE"
    SUCCESS = "SUCCESS"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"
    PROGRESS = "PROGRESS"
    SECTION = "SECTION"
    CANCELLED = "CANCELLED"
    SKIPPED = "SKIPPED"
    SUMMARY = "SUMMARY"


class LogVerbosity(str, Enum):
    """Tingkat kedalaman informasi yang ditampilkan pada Console GUI."""

    NORMAL = "NORMAL"
    VERBOSE = "VERBOSE"
    DEBUG = "DEBUG"


class LogModule(str, Enum):
    """Nama modul standar yang konsisten di seluruh komponen HILALONE."""

    SYSTEM = "SYSTEM"
    LOGGING = "LOGGING"
    SESSION = "SESSION"
    INPUT = "INPUT"
    SEQUENCE = "SEQUENCE"
    VALIDATION = "VALIDATION"
    CALIBRATION = "CALIBRATION"
    FLAT = "FLAT"
    STACKING = "STACKING"
    BACKGROUND = "BACKGROUND"
    ENHANCEMENT = "ENHANCEMENT"
    HISTOGRAM = "HISTOGRAM"
    CURVE = "CURVE"
    DISPLAY = "DISPLAY"
    AHD = "AHD"
    MEASUREMENT = "MEASUREMENT"
    GEOMETRY = "GEOMETRY"
    OUTPUT = "OUTPUT"
    EXPORT = "EXPORT"
    VIEWER = "VIEWER"
    UPDATE = "UPDATE"
    HELP = "HELP"
    ERROR = "ERROR"


# Pemetaan nama modul alias/lama ke nama modul standar HILALONE
_MODULE_ALIAS_MAP: dict[str, str] = {
    "SYSTEM": LogModule.SYSTEM.value,
    "MAIN": LogModule.SYSTEM.value,
    "APP": LogModule.SYSTEM.value,
    "LOGGING": LogModule.LOGGING.value,
    "LOG": LogModule.LOGGING.value,
    "SESSION": LogModule.SESSION.value,
    "PIPELINE": LogModule.SESSION.value,
    "STAGE": LogModule.SESSION.value,
    "INPUT": LogModule.INPUT.value,
    "FITS": LogModule.INPUT.value,
    "TIFF": LogModule.INPUT.value,
    "RAW": LogModule.INPUT.value,
    "VIDEO": LogModule.INPUT.value,
    "SER": LogModule.INPUT.value,
    "DATA": LogModule.INPUT.value,
    "METADATA": LogModule.INPUT.value,
    "IO": LogModule.INPUT.value,
    "SEQUENCE": LogModule.SEQUENCE.value,
    "FRAME_SELECTION": LogModule.SEQUENCE.value,
    "VALIDATION": LogModule.VALIDATION.value,
    "CHECK": LogModule.VALIDATION.value,
    "CALIBRATION": LogModule.CALIBRATION.value,
    "FLAT": LogModule.FLAT.value,
    "MASTER_FLAT": LogModule.FLAT.value,
    "STACKING": LogModule.STACKING.value,
    "BACKGROUND": LogModule.BACKGROUND.value,
    "ENHANCEMENT": LogModule.ENHANCEMENT.value,
    "CLAHE": LogModule.ENHANCEMENT.value,
    "HISTOGRAM": LogModule.HISTOGRAM.value,
    "CURVE": LogModule.CURVE.value,
    "CURVES": LogModule.CURVE.value,
    "DISPLAY": LogModule.DISPLAY.value,
    "PREVIEW": LogModule.DISPLAY.value,
    "THEME": LogModule.DISPLAY.value,
    "TOOLS": LogModule.DISPLAY.value,
    "AHD": LogModule.AHD.value,
    "YOLO": LogModule.AHD.value,
    "DETECTION": LogModule.AHD.value,
    "MEASUREMENT": LogModule.MEASUREMENT.value,
    "QUANTITATIVE": LogModule.MEASUREMENT.value,
    "PHOTOMETRY": LogModule.MEASUREMENT.value,
    "MORPHOMETRY": LogModule.MEASUREMENT.value,
    "GEOMETRY": LogModule.GEOMETRY.value,
    "CURVATURE": LogModule.GEOMETRY.value,
    "OUTPUT": LogModule.OUTPUT.value,
    "SNAPSHOT": LogModule.OUTPUT.value,
    "EXPORT": LogModule.EXPORT.value,
    "VIEWER": LogModule.VIEWER.value,
    "VIEW": LogModule.VIEWER.value,
    "ERROR": LogModule.ERROR.value,
}


def normalize_module_name(module: str | LogModule) -> str:
    """Menormalisasi nama modul agar konsisten dengan standar penamaan HILALONE."""
    if isinstance(module, LogModule):
        return module.value
    cleaned = str(module or "SYSTEM").strip().upper()
    if not cleaned:
        return LogModule.SYSTEM.value
    return _MODULE_ALIAS_MAP.get(cleaned, cleaned)


_MODULE_TO_CATEGORY_MAP: dict[str, str] = {
    LogModule.INPUT.value: "IMAGE",
    "IMAGE": "IMAGE",
    LogModule.SEQUENCE.value: "IMAGE",
    LogModule.VIEWER.value: "IMAGE",
    LogModule.DISPLAY.value: "IMAGE",
    LogModule.SESSION.value: "PROCESSING",
    "PROCESSING": "PROCESSING",
    LogModule.VALIDATION.value: "PROCESSING",
    LogModule.BACKGROUND.value: "PROCESSING",
    LogModule.ENHANCEMENT.value: "PROCESSING",
    LogModule.HISTOGRAM.value: "PROCESSING",
    LogModule.CURVE.value: "PROCESSING",
    LogModule.CALIBRATION.value: "CALIBRATION",
    LogModule.FLAT.value: "CALIBRATION",
    LogModule.STACKING.value: "STACKING",
    LogModule.AHD.value: "AHD",
    LogModule.MEASUREMENT.value: "PROCESSING",
    LogModule.GEOMETRY.value: "PROCESSING",
    LogModule.OUTPUT.value: "EXPORT",
    LogModule.EXPORT.value: "EXPORT",
    LogModule.SYSTEM.value: "SYSTEM",
    LogModule.LOGGING.value: "SYSTEM",
    LogModule.UPDATE.value: "SYSTEM",
    LogModule.HELP.value: "SYSTEM",
    LogModule.ERROR.value: "SYSTEM",
}


def map_module_to_category(module: str | LogModule) -> str:
    """Memetakan modul internal HILALONE ke 7 kategori log standar (IMAGE/PROCESSING/CALIBRATION/STACKING/AHD/EXPORT/SYSTEM)."""
    norm = normalize_module_name(module)
    return _MODULE_TO_CATEGORY_MAP.get(norm, "SYSTEM")


# ============================================================================
# PALET WARNA SEMANTIK — STANDARD DARK & NIGHT VISION RED
# ============================================================================

STANDARD_DARK_LOG_PALETTE: dict[str, str] = {
    LogLevel.INFO.value: "#C7D5E8",
    LogLevel.SUCCESS.value: "#65DDA5",
    LogLevel.WARNING.value: "#F0B65C",
    LogLevel.ERROR.value: "#FF7777",
    LogLevel.CRITICAL.value: "#FF4242",
    LogLevel.PROGRESS.value: "#57CFFF",
    LogLevel.DEBUG.value: "#8292AA",
    LogLevel.SECTION.value: "#EAF3FF",
    LogLevel.CANCELLED.value: "#F0B65C",
    LogLevel.SKIPPED.value: "#94A3B8",
}

NIGHT_VISION_RED_LOG_PALETTE: dict[str, str] = {
    LogLevel.INFO.value: "#D9AAAA",
    LogLevel.SUCCESS.value: "#FFA8A8",
    LogLevel.WARNING.value: "#F3A18D",
    LogLevel.ERROR.value: "#FF6666",
    LogLevel.CRITICAL.value: "#FF3333",
    LogLevel.PROGRESS.value: "#F28F8F",
    LogLevel.DEBUG.value: "#A87878",
    LogLevel.SECTION.value: "#FFD0D0",
    LogLevel.CANCELLED.value: "#F3A18D",
    LogLevel.SKIPPED.value: "#B88686",
}


def get_log_color(level: LogLevel | str, *, night_vision: bool = False) -> str:
    """Mengembalikan kode warna hex untuk level/event tertentu berdasarkan tema aktif."""
    lvl_key = level.value if isinstance(level, LogLevel) else str(level).strip().upper()
    palette = NIGHT_VISION_RED_LOG_PALETTE if night_vision else STANDARD_DARK_LOG_PALETTE
    default_color = "#D9AAAA" if night_vision else "#C7D5E8"
    return palette.get(lvl_key, default_color)


def is_semibold_level(level: LogLevel | str) -> bool:
    """Menentukan apakah pesan dengan level ini ditampilkan dengan ketebalan semibold."""
    lvl_key = level.value if isinstance(level, LogLevel) else str(level).strip().upper()
    return lvl_key in {
        LogLevel.SUCCESS.value,
        LogLevel.CRITICAL.value,
        LogLevel.SECTION.value,
    }


def format_duration(
    duration_ms: float | int | None = None,
    *,
    duration_s: float | int | None = None,
    include_label: bool = True,
) -> str:
    """Memformat durasi secara terpusat ke format standar ``Duration: 0.00 s``.

    Aturan:
      1. Menerima ``duration_ms`` (milidetik) ATAU ``duration_s`` (detik).
      2. Mengonversi milidetik menjadi detik tepat satu kali (``sec = ms / 1000.0``).
      3. Membulatkan tampilan menjadi dua angka desimal (``0.00 s``).
      4. Mencegah kesalahan konversi ganda dan menjaga presisi nilai internal.
    """
    if duration_s is not None:
        sec = max(0.0, float(duration_s))
    elif duration_ms is not None:
        sec = max(0.0, float(duration_ms) / 1000.0)
    else:
        sec = 0.0

    if include_label:
        return f"Duration: {sec:.2f} s"
    return f"{sec:.2f} s"


def format_details_kv(details: dict[str, Any] | None) -> str:
    """Memformat dictionary detail tambahan menjadi teks ``key=value`` yang ringkas dan jujur.

    Khusus untuk field durasi (``duration_ms``, ``duration_s``, ``processing_time_sec``),
    selalu diformat menggunakan ``format_duration()`` menjadi ``Duration: 0.00 s``.
    """
    if not details:
        return ""
    parts: list[str] = []
    duration_formatted: str | None = None

    for k, v in details.items():
        if v is None or v == "":
            continue
        if k == "traceback":
            # Traceback lengkap disimpan untuk mode DEBUG / diagnostic file
            continue
        if k == "duration_ms" and isinstance(v, (int, float)):
            if duration_formatted is None:
                duration_formatted = format_duration(duration_ms=float(v))
            continue
        if k in ("duration_s", "processing_time_sec") and isinstance(v, (int, float)):
            if duration_formatted is None:
                duration_formatted = format_duration(duration_s=float(v))
            continue
        if isinstance(v, float):
            parts.append(f"{k}={v:.4g}")
        elif isinstance(v, (dict, list, tuple)):
            if len(v) == 0:
                continue
            if isinstance(v, dict):
                inner = ", ".join(
                    f"{ik}={iv:.4g}" if isinstance(iv, float) else f"{ik}={iv}"
                    for ik, iv in v.items()
                    if iv is not None
                )
                if inner:
                    parts.append(f"{k}={{{inner}}}")
            else:
                if len(v) <= 6:
                    inner_seq = ", ".join(str(x) for x in v)
                    parts.append(f"{k}=[{inner_seq}]")
                else:
                    parts.append(f"{k}=[{len(v)} items]")
        else:
            parts.append(f"{k}={v}")

    if duration_formatted is not None:
        parts.append(duration_formatted)
    return ", ".join(parts)


@dataclass(frozen=True)
class LogEvent:
    """Satu peristiwa pencatatan ilmiah pada HILALONE.

    Menyimpan informasi waktu presisi milidetik (UI) dan ISO 8601 ber-timezone (file),
    Run ID / Session ID, nomor urut sekuensial, level, jenis event, modul, pesan utama,
    serta detail terstruktur.
    """

    timestamp: str
    iso_timestamp: str
    session_id: str
    run_id: str
    sequence: int
    level: LogLevel
    event_type: LogEventType
    module: str
    message: str
    details: dict[str, Any] = field(default_factory=dict)
    action: str = ""
    detail_text: str = ""
    min_verbosity: LogVerbosity = LogVerbosity.NORMAL
    emitted_under_verbosity: LogVerbosity = LogVerbosity.NORMAL
    raw_block: str | None = None
    category: str = ""
    verbose_lines: tuple[str, ...] = ()
    debug_lines: tuple[str, ...] = ()
    caller_info: str = ""
    thread_id: int = 0
    thread_name: str = ""

    @property
    def effective_category(self) -> str:
        """Kategori log terstandar (IMAGE/PROCESSING/CALIBRATION/STACKING/AHD/EXPORT/SYSTEM)."""
        return self.category or map_module_to_category(self.module)

    @property
    def detail(self) -> str:
        """Properti kompatibilitas untuk kode/tes yang membaca ``entry.detail``."""
        if self.detail_text:
            return self.detail_text
        return format_details_kv(self.details)

    def format_line(self, *, use_iso_timestamp: bool = False) -> str:
        """Memformat event menjadi satu baris teks standar HILALONE:
        ``[TIMESTAMP] [LEVEL] [MODULE] MESSAGE | DETAILS``
        atau format khusus untuk ``SECTION`` dan ``SUMMARY``.
        """
        if self.raw_block is not None:
            return self.raw_block

        if self.level == LogLevel.SECTION or self.event_type == LogEventType.SECTION:
            title = self.message.strip().strip("=").strip()
            return f"=== {title.upper()} ==="

        ts_str = self.iso_timestamp if use_iso_timestamp else self.timestamp
        lvl_str = self.level.value
        mod_str = self.module

        # Gabungkan detail_text dan details key=value tanpa duplikasi
        det_str = self.detail_text.strip()
        kv_str = format_details_kv(self.details)
        if det_str and kv_str:
            # Hindari duplikasi "Duration: X.XX s" jika sudah ada di det_str
            if "Duration:" in det_str and "Duration:" in kv_str:
                kv_items = [item.strip() for item in kv_str.split(",") if not item.strip().startswith("Duration:")]
                kv_str = ", ".join(kv_items)
            combined_detail = f"{det_str} | {kv_str}" if (kv_str and kv_str not in det_str) else det_str
        elif det_str:
            combined_detail = det_str
        else:
            combined_detail = kv_str

        base = f"[{ts_str}] [{lvl_str}] [{mod_str}] {self.message}"
        if combined_detail:
            return f"{base} | {combined_detail}"
        return base

    def to_jsonl_dict(self) -> dict[str, Any]:
        """Menghasilkan representasi dictionary terstruktur yang siap diserialisasi ke JSONL."""
        clean_details: dict[str, Any] = {}
        if self.detail_text and "detail" not in self.details:
            clean_details["info"] = self.detail_text
        for k, v in self.details.items():
            if v is not None:
                clean_details[k] = v
        payload: dict[str, Any] = {
            "timestamp": self.iso_timestamp,
            "session_id": self.session_id,
            "run_id": self.run_id,
            "sequence": self.sequence,
            "level": self.level.value,
            "event_type": self.event_type.value,
            "category": self.effective_category,
            "module": self.module,
            "message": self.message,
            "details": clean_details,
        }
        if self.verbose_lines:
            payload["verbose_lines"] = list(self.verbose_lines)
        if self.debug_lines:
            payload["debug_lines"] = list(self.debug_lines)
        if self.caller_info:
            payload["caller"] = self.caller_info
        if self.thread_id:
            payload["thread_id"] = self.thread_id
            payload["thread_name"] = self.thread_name
        return payload


# Alias untuk menjaga kompatibilitas mundur dengan kode yang mengimpor LogEntry
LogEntry = LogEvent


from hilalone.core.logging.aligned_summary import (
    format_aligned_row,
    format_aligned_summary,
    format_duration_seconds,
)


@dataclass(frozen=True)
class ProcessingRunSummary:
    """Data terstruktur untuk mencetak blok PROCESSING SUMMARY di akhir pemrosesan otomatis
    menggunakan tata letak tiga kolom sejajar (Addendum Typography & Alignment)."""

    run_id: str
    status: str  # "SUCCESS", "PARTIAL", "FAILED", "CANCELLED"
    profile: str
    input_frames: int
    frames_processed: int
    frames_excluded: int
    flat_calibration_status: str  # "APPLIED", "SKIPPED", "FAILED"
    stacking_status: str          # "COMPLETED", "SKIPPED", "FAILED", "CANCELLED"
    background_status: str        # "COMPLETED", "SKIPPED", "FAILED", "CANCELLED"
    enhancement_status: str       # "COMPLETED", "SKIPPED", "FAILED", "CANCELLED"
    histogram_status: str         # "COMPLETED", "SKIPPED", "FAILED", "CANCELLED"
    curve_status: str = "NOT USED"  # "APPLIED", "NOT USED"
    output_files: tuple[str, ...] = ()
    processing_time_sec: float = 0.0
    # Informasi tambahan opsional untuk pengelompokan bagian (Addendum Section III)
    session_id: str | None = None
    input_mode: str | None = None
    session_started: str | None = None
    session_completed: str | None = None
    input_files_summary: str | None = None
    compatible_frames: int | None = None
    incompatible_frames: int | None = None
    master_flat_status: str | None = None
    output_filename: str | None = None
    output_format: str | None = None
    output_location: str | None = None
    output_dtype: str | None = None
    save_status: str | None = None
    input_loading_sec: float | None = None
    workflow_idle_sec: float | None = None
    save_dialog_sec: float | None = None
    image_write_sec: float | None = None
    end_to_end_sec: float | None = None

    def format_summary_block(self, *, label_width: int = 25, max_value_width: int | None = 68) -> str:
        """Memformat blok ringkasan eksekusi dengan pengelompokan 5 bagian dan titik dua sejajar sempurna."""
        out_str = ", ".join(self.output_files) if self.output_files else "In-memory (Ready to Save)"
        proc_dur_str = format_duration_seconds(duration_s=self.processing_time_sec)

        if self.status == "CANCELLED":
            footer_title = "AUTOMATED PROCESSING CANCELLED"
        elif self.status == "FAILED":
            footer_title = "AUTOMATED PROCESSING FAILED"
        else:
            footer_title = "AUTOMATED PROCESSING COMPLETED"

        # 1. SESSION INFORMATION
        session_items: list[tuple[str, Any]] = [
            ("Run ID", self.run_id),
        ]
        if self.session_id:
            session_items.append(("Session ID", self.session_id))
        session_items.extend([
            ("Status", self.status),
            ("Profile", self.profile),
        ])
        if self.input_mode:
            session_items.append(("Input mode", self.input_mode))
        if self.session_started:
            session_items.append(("Session started", self.session_started))
        if self.session_completed:
            session_items.append(("Session completed", self.session_completed))

        # 2. INPUT INFORMATION
        input_items: list[tuple[str, Any]] = []
        if self.input_files_summary:
            input_items.append(("Input files", self.input_files_summary))
        input_items.append(("Input frames", self.input_frames))
        if self.compatible_frames is not None:
            input_items.append(("Compatible frames", self.compatible_frames))
        if self.incompatible_frames is not None:
            input_items.append(("Incompatible frames", self.incompatible_frames))
        input_items.extend([
            ("Frames processed", self.frames_processed),
            ("Frames excluded", self.frames_excluded),
        ])

        # 3. PROCESSING RESULTS
        proc_items: list[tuple[str, Any]] = [
            ("Flat Calibration", self.flat_calibration_status),
        ]
        if self.master_flat_status:
            proc_items.append(("Master Flat", self.master_flat_status))
        proc_items.extend([
            ("Image Stacking", self.stacking_status),
            ("Background Extraction", self.background_status),
            ("Image Enhancement", self.enhancement_status),
            ("Histogram Transformation", self.histogram_status),
            ("Curve Processing", self.curve_status),
        ])

        # 4. OUTPUT INFORMATION
        output_items: list[tuple[str, Any]] = []
        if self.output_filename:
            output_items.append(("Output filename", self.output_filename))
        if self.output_format:
            output_items.append(("Output format", self.output_format))
        if self.output_location:
            output_items.append(("Output location", self.output_location))
        else:
            output_items.append(("Output", out_str))
        if self.output_dtype:
            output_items.append(("Data type", self.output_dtype))
        if self.save_status:
            output_items.append(("Save status", self.save_status))

        # 5. TIME SUMMARY
        time_items: list[tuple[str, Any]] = []
        if self.input_loading_sec is not None:
            time_items.append(("Input loading duration", format_duration_seconds(duration_s=self.input_loading_sec)))
        time_items.append(("Processing duration", proc_dur_str))
        if self.workflow_idle_sec is not None:
            time_items.append(("Workflow idle duration", format_duration_seconds(duration_s=self.workflow_idle_sec)))
        if self.save_dialog_sec is not None:
            time_items.append(("Save dialog duration", format_duration_seconds(duration_s=self.save_dialog_sec)))
        if self.image_write_sec is not None:
            time_items.append(("Image write duration", format_duration_seconds(duration_s=self.image_write_sec)))
        if self.end_to_end_sec is not None:
            time_items.append(("Total end-to-end duration", format_duration_seconds(duration_s=self.end_to_end_sec)))

        sections: list[tuple[str, list[tuple[str, Any]]]] = [
            ("SESSION INFORMATION", session_items),
            ("INPUT INFORMATION", input_items),
            ("PROCESSING RESULTS", proc_items),
            ("OUTPUT INFORMATION", output_items),
            ("TIME SUMMARY", time_items),
        ]
        return format_aligned_summary(
            sections,
            title="PROCESSING SUMMARY",
            footer=footer_title,
            label_width=label_width,
            max_value_width=max_value_width,
        )
