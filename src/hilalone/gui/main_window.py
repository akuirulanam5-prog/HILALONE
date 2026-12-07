"""Jendela utama HILALONE v0.1: Single Image, Multiple Images, Sequence Navigator, & Image Viewer.

Berkas ini hanya mengurus TAMPILAN. Pembacaan, pengurutan, dan validasi berkas
dilakukan oleh ``hilalone.input_manager`` (sesuai aturan: GUI tanpa logika
pemrosesan).
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
import logging
from pathlib import Path
import math
import os
import sys
import time
from typing import TYPE_CHECKING, Any, Callable, Iterable

from PySide6.QtCore import QEventLoop, QSettings, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QPixmap, QTransform
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDockWidget,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMenuBar,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from hilalone import APP_NAME, APP_SUBTITLE, __version__
from hilalone.ahd.cache import AhdCacheKey, AhdInferenceCache
from hilalone.ahd.models import (
    AHD_ALPHA_DISCLAIMER,
    AHD_CONFIDENCE_PRESETS,
    AHD_SCAN_MODE_DEEP,
    AHD_SCAN_MODE_DEEP_FULL,
    AHD_SCAN_MODE_PRESETS,
    AHD_SCAN_MODE_STANDARD,
    AHD_TOOLTIP_TEXT,
    AhdImageIdentity,
    AhdInferenceParams,
    AhdInferenceResult,
    AhdStatus,
    load_default_ahd_params,
)
from hilalone.core.logging import (
    LogModule,
    ProcessingRunSummary,
    format_duration,
    log_ahd_inference_result,
    log_image_input_loaded,
    log_master_flat_prepared,
    log_output_saved,
    log_pipeline_execution_details,
    log_sequence_validation_report,
    set_active_logger,
)
from hilalone.core.storage import get_source_directory_manager
from hilalone.gui.accordion import AccordionGroup, AccordionHeader, AccordionSection
from hilalone.gui.console_panel import ConsoleLogPanel, LogEntry, LogLevel, LogManager
from hilalone.gui.icons import create_themed_vector_icon, create_vector_icon
from hilalone.gui.image_viewer import ImageViewer
from hilalone.gui.resources import get_app_icon, get_header_logo_pixmap, get_user_config_path
from hilalone.gui.state_manager import ProcessingState, ProcessingStateManager
from hilalone.gui.styles import ThemeMode, get_theme_stylesheet
from hilalone.gui.theme.main_processing_tokens import get_theme_tokens
from hilalone.gui.top_panels import FrameListPanel, ImageInfoPanel, OpenImagePanel
from hilalone.updates.models import GITHUB_NEW_ISSUE_URL, UpdateCheckResult
from hilalone.updates.update_preferences import (
    AUTO_UPDATE_STARTUP_DELAY_MS,
    REMINDER_DELAY_INTERVAL,
    UpdatePreferences,
    load_update_preferences,
    record_check_timestamp,
    record_notification_shown,
    save_update_preferences,
    should_run_automatic_check,
    should_show_update_notification,
    snooze_update_reminder,
    utc_now,
)
from hilalone.input_manager.image_reader import (
    ImageInfo,
    ImageReadError,
    MultiHduFitsError,
    MultiPageTiffError,
    supported_extensions,
)
from hilalone.input_manager.models import (
    FrameStatus,
    InputMode,
    SequenceFrameEntry,
)
from hilalone.input_manager.sequence_manager import SequenceManager
from hilalone.processing.processing_models import (
    BackgroundModelMethod,
    PipelineResult,
    PipelineStage,
    PreviewMode,
    ProcessingError,
    ProcessingProfile,
    ProtectedRegionROI,
    StretchMethod,
)
from hilalone.processing.stacking.models import (
    StackingError,
    StackingProfile,
    StackingResult,
)

if TYPE_CHECKING:
    import numpy as np
    from hilalone.ahd.detector import AhdDetector
    from hilalone.gui.about_dialog import AboutDialog
    from hilalone.gui.ahd_worker import AhdWorker
    from hilalone.gui.curves_window import CurvesWindow
    from hilalone.gui.histogram_window import HistogramWindow
    from hilalone.gui.info_dialog import ImageInformationDialog
    from hilalone.gui.pipeline_worker import PipelineWorker
    from hilalone.gui.stacking_worker import StackingWorker
    from hilalone.gui.update_dialog import UpdateDialog
    from hilalone.gui.update_notification_dialog import UpdateNotificationDialog
    from hilalone.input_manager.adapters.fits_reader import FitsHduSummary
    from hilalone.input_manager.adapters.tiff_reader import TiffPageSummary
    from hilalone.processing.processing_models import (
        BackgroundExtractionConfig,
        BackgroundExtractionResult,
        HistogramTransformConfig,
        HistogramTransformResult,
        ImageEnhancementConfig,
        ImageEnhancementResult,
    )
    from hilalone.processing.profile_manager import UnifiedProfileConfig
    from hilalone.processing.stacking.models import (
        FlatCompatibilityCheckResult,
        LoadedMasterFlat,
        PreStackValidationReport,
    )
    from hilalone.updates.update_worker import UpdateWorker

_UNAVAILABLE_TEXT = "Tidak tersedia"
FITS_UNAVAILABLE = _UNAVAILABLE_TEXT
RAW_UNAVAILABLE = _UNAVAILABLE_TEXT
SER_UNAVAILABLE = _UNAVAILABLE_TEXT
VIDEO_UNAVAILABLE = _UNAVAILABLE_TEXT
VIDEO_EXTENSIONS: tuple[str, ...] = ("mp4", "mov", "avi")
SER_EXTENSIONS: tuple[str, ...] = ("ser",)

EMPTY_VALUE = "-"
STATUS_EMPTY = "Belum ada gambar dibuka."
STACKING_HONESTY_NOTE = "Kesiapan struktural bukan berarti stacking sudah dijalankan."

# Kelompok A: INPUT & SEQUENCE
_SECTION_A_ROWS: tuple[tuple[str, str], ...] = (
    ("input_mode", "Mode input"),
    ("frame_count", "Jumlah frame"),
    ("active_frame", "Frame aktif"),
    ("sort_method", "Metode pengurutan"),
    ("compatible_count", "Jumlah kompatibel"),
    ("incompatible_count", "Jumlah inkompatibel"),
    ("error_count", "Jumlah error"),
    ("stacking_requirement", "Stacking"),
    ("structural_readiness", "Kesiapan struktural"),
    ("stacking_note", "Keterangan"),
    ("sequence_info", "Ringkasan"),
)

# Kelompok B: IMAGE INFORMATION
_SECTION_B_ROWS: tuple[tuple[str, str], ...] = (
    ("file_name", "Nama file"),
    ("file_format", "Format"),
    ("active_resolution", "Resolusi aktif"),
    ("full_resolution", "Resolusi penuh"),
    ("width", "Lebar"),
    ("height", "Tinggi"),
    ("orientation", "Orientasi"),
)

# Kelompok C: SENSOR INFORMATION
_SECTION_C_ROWS: tuple[tuple[str, str], ...] = (
    ("channels", "Sensor channels"),
    ("cfa_pattern", "CFA pattern"),
    ("storage_dtype", "Storage dtype"),
    ("white_level", "White level"),
    ("black_level", "Black level"),
    ("preview_info", "RGB preview"),
    ("bit_depth", "Bit depth"),
)

# Kelompok D (RAW): Metadata RAW
_SECTION_RAW_ROWS: tuple[tuple[str, str], ...] = (
    ("camera_model", "Camera make/model"),
    ("iso", "ISO"),
    ("shutter_speed", "Shutter speed"),
    ("aperture", "Aperture"),
    ("focal_length", "Focal length"),
    ("white_balance", "White balance"),
    ("timestamp", "Timestamp"),
    ("demosaic_note", "Catatan RAW"),
    ("fits_metadata", "Metadata sumber"),
)

# Kelompok D (FITS) — Sub-kelompok A: STRUKTUR DATA
_FITS_STRUCT_ROWS: tuple[tuple[str, str], ...] = (
    ("fits_bitpix", "BITPIX"),
    ("fits_naxis", "NAXIS"),
    ("fits_naxis1", "NAXIS1 (Width)"),
    ("fits_naxis2", "NAXIS2 (Height)"),
    ("fits_bscale", "BSCALE"),
    ("fits_bzero", "BZERO"),
    ("fits_blank", "BLANK"),
)

# Kelompok D (FITS) — Sub-kelompok B: INFORMASI OBSERVASI
_FITS_OBS_ROWS: tuple[tuple[str, str], ...] = (
    ("fits_date_obs", "DATE-OBS"),
    ("fits_date", "DATE"),
    ("fits_time_obs", "TIME-OBS"),
    ("fits_exptime", "EXPTIME"),
    ("fits_gain", "GAIN"),
    ("fits_filter", "FILTER"),
    ("fits_object", "OBJECT"),
)

# Kelompok D (FITS) — Sub-kelompok C: INFORMASI INSTRUMEN
_FITS_INST_ROWS: tuple[tuple[str, str], ...] = (
    ("fits_instrume", "INSTRUME"),
    ("fits_telescop", "TELESCOP"),
    ("fits_observer", "OBSERVER"),
    ("fits_detector", "DETECTOR"),
)

# Kelompok D (VIDEO): Informasi Video
_SECTION_VIDEO_ROWS: tuple[tuple[str, str], ...] = (
    ("video_container", "Container & Ukuran"),
    ("video_stream", "Video stream"),
    ("video_codec", "Video codec"),
    ("video_pix_fmt", "Pixel format"),
    ("video_fps", "Frame rate"),
    ("video_time_base", "time_base"),
    ("video_frame_pts", "Timestamp frame"),
    ("video_duration", "Durasi"),
    ("video_bit_rate", "Bit rate"),
    ("video_color_meta", "Color metadata"),
    ("video_honesty_note", "Catatan video"),
)

# Kelompok D (SER): Informasi SER
_SECTION_SER_ROWS: tuple[tuple[str, str], ...] = (
    ("ser_file_id", "FileID & LuID"),
    ("ser_file_size", "Ukuran file"),
    ("ser_color_id", "ColorID"),
    ("ser_cfa_pattern", "Pola CFA"),
    ("ser_resolution", "Resolusi"),
    ("ser_pixel_depth", "Pixel depth"),
    ("ser_endianness", "Byte order"),
    ("ser_frame_count", "Jumlah frame"),
    ("ser_observer", "Observer"),
    ("ser_instrument", "Instrument"),
    ("ser_telescope", "Telescope"),
    ("ser_datetime_local", "DateTime (Lokal)"),
    ("ser_datetime_utc", "DateTime (UTC)"),
    ("ser_trailer_status", "Trailer timestamp"),
    ("ser_frame_timestamp", "Timestamp frame"),
    ("ser_honesty_note", "Catatan SER"),
)

# Kelompok E: IMAGE PROCESSING (Informasi Pra-Stacking)
_PROC_INFO_ROWS: tuple[tuple[str, str], ...] = (
    ("proc_total_frames", "Total frame"),
    ("proc_compatible_frames", "Frame kompatibel"),
    ("proc_incompatible_frames", "Frame inkompatibel"),
    ("proc_error_frames", "Frame error"),
    ("proc_method", "Metode stacking"),
    ("proc_flat_status", "Status flat"),
)

# Kelompok E: IMAGE PROCESSING (Rincian Kalibrasi Master Flat)
_PROC_FLAT_ROWS: tuple[tuple[str, str], ...] = (
    ("flat_source_info", "File / Sequence"),
    ("flat_format_meta", "Format & Dimensi"),
    ("flat_compat_status", "Kompatibilitas"),
    ("flat_norm_status", "Normalisasi"),
    ("flat_invalid_pixels", "Invalid pixels"),
)

# Kelompok E: IMAGE PROCESSING (Hasil Stacking)
_PROC_RESULT_ROWS: tuple[tuple[str, str], ...] = (
    ("res_status", "Status hasil"),
    ("res_frames_used", "Frame digunakan"),
    ("res_algorithm", "Algoritma"),
    ("res_dtype_range", "Data & rentang"),
    ("res_rejected_samples", "Sampel ditolak"),
    ("res_history", "Riwayat proses"),
)

# Kelompok E: AUTOMATED IMAGE PROCESSING (Hasil Pipeline)
_PROC_PIPELINE_ROWS: tuple[tuple[str, str], ...] = (
    ("pipe_stage", "Tahap akhir"),
    ("pipe_profile", "Profil"),
    ("pipe_bg_summary", "Background"),
    ("pipe_enh_summary", "Enhancement"),
    ("pipe_hist_summary", "Stretch visual"),
    ("pipe_gradient_reduc", "Reduksi gradien"),
    ("pipe_overcorrection", "Overcorrection"),
)

# Baris sequence yang hanya relevan pada mode Multiple Images
_MULTI_ONLY_KEYS: frozenset[str] = frozenset(
    {
        "frame_count",
        "active_frame",
        "sort_method",
        "compatible_count",
        "incompatible_count",
        "error_count",
        "structural_readiness",
        "stacking_note",
        "sequence_info",
    }
)


def format_metadata_label(info: ImageInfo | None) -> str:
    """Label bagian metadata yang menyesuaikan format berkas (Informasi FITS, Metadata RAW, Informasi Video, Informasi SER, atau generik)."""
    if info is not None:
        if info.raw_metadata is not None:
            return "Metadata RAW"
        if info.fits_header is not None:
            return "Informasi FITS"
        if info.video_metadata is not None:
            return "Informasi Video"
        if info.ser_metadata is not None:
            return "Informasi SER"
    return "Metadata sumber"


def format_channels(info: ImageInfo) -> str:
    """Teks jumlah kanal sensor; jujur 'Tidak diketahui' bila tidak dapat dipastikan."""
    if info.raw_metadata is not None and info.raw_metadata.is_cfa_mosaic:
        return (
            f"1 (Sensor CFA Mosaic: {info.raw_metadata.cfa_pattern_str}) | "
            "Preview: 3 (RGB Demosaiced)"
        )
    if info.ser_metadata is not None and info.ser_metadata.is_cfa_mosaic:
        return (
            f"1 (Sensor CFA Mosaic: {info.ser_metadata.cfa_pattern_str}) | "
            "Preview: 3 (RGB Demosaiced)"
        )
    if info.channels is None:
        return "Tidak diketahui"
    names = {1: "monokrom", 3: "RGB", 4: "RGBA"}
    return f"{info.channels} ({names.get(info.channels, 'kanal')})"


def format_preview_channels_and_depth(info: ImageInfo) -> str:
    """Teks informasi kanal dan bit depth khusus untuk representasi pratinjau layar."""
    if info.raw_metadata is not None and info.raw_metadata.is_cfa_mosaic:
        return f"3 kanal (RGB Demosaiced), {info.preview_bit_depth}-bit"
    if info.ser_metadata is not None and info.ser_metadata.is_cfa_mosaic:
        return f"3 kanal (RGB Demosaiced), {info.preview_bit_depth}-bit"
    if info.channels == 1 and not info.has_alpha:
        return f"1 kanal (Monokrom), {info.preview_bit_depth}-bit"
    if info.channels == 4 or info.has_alpha:
        return f"4 kanal (RGBA), {info.preview_bit_depth}-bit"
    return f"3 kanal (RGB), {info.preview_bit_depth}-bit"


def format_bit_depth(info: ImageInfo) -> str:
    """Teks bit depth yang membedakan data asli dan preview layar.

    Khusus untuk berkas Camera RAW, container penyimpanan ``uint16`` TIDAK diklaim
    sebagai presisi efektif 16-bit sensor; yang ditampilkan adalah Storage dtype,
    White level aktual dari sensor/kamera, dan Display preview.
    """
    if info.raw_metadata is not None:
        storage_dtype = info.dtype_str or "uint16"
        wl = info.raw_metadata.white_level
        wl_text = str(wl) if wl is not None else "Tidak tersedia"
        return (
            f"Storage dtype: {storage_dtype} | White level: {wl_text} | "
            f"Display preview: {info.preview_bit_depth}-bit"
        )
    if info.original_bit_depth is None:
        original = "tidak diketahui"
    else:
        suffix = " float" if info.original_is_float else ""
        if info.stored_dtype_str and info.dtype_str and info.stored_dtype_str != info.dtype_str:
            dtype_note = f" ({info.dtype_str}; stored {info.stored_dtype_str})"
        else:
            dtype_note = ""
        original = f"{info.original_bit_depth}-bit{suffix}{dtype_note}"
    return f"Original: {original} | Display Preview: {info.preview_bit_depth}-bit"


def format_orientation(info: ImageInfo) -> str:
    """Teks orientasi EXIF asli, dan catatan bahwa rotasi hanya untuk preview."""
    if not info.orientation_applied:
        return info.exif_orientation
    return (
        f"{info.exif_orientation} (hanya pada preview)\n"
        f"Ukuran tersimpan: {info.stored_width} × {info.stored_height} px"
    )


def format_exposure_time(value: Any) -> str:
    """Memformat nilai exposure time (detik) ke satuan s, ms, atau µs untuk tampilan GUI.

    Aturan:
      * ``>= 1`` detik        -> ditampilkan dalam ``s``
      * ``>= 0.001`` & ``< 1`` -> ditampilkan dalam ``ms``
      * ``< 0.001`` detik     -> ditampilkan dalam ``µs``
      * Maksimal 2 angka desimal, tanpa angka nol buntut (*trailing zeros*) yang
        tidak perlu, dan tanpa notasi ilmiah untuk nilai normal.
      * Nilai ``None``, ``NaN``, ``Infinity``, nol, atau negatif dikembalikan
        sebagai ``"Tidak tersedia"``.
      * Fungsi ini murni untuk lapisan presentasi GUI dan tidak mengubah nilai
        header FITS asli.
    """
    if value is None or isinstance(value, bool):
        return FITS_UNAVAILABLE
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped or stripped == FITS_UNAVAILABLE:
            return FITS_UNAVAILABLE
        try:
            sec = float(stripped)
        except ValueError:
            return FITS_UNAVAILABLE
    else:
        try:
            sec = float(value)
        except (TypeError, ValueError):
            return FITS_UNAVAILABLE

    if not math.isfinite(sec) or sec <= 0.0:
        return FITS_UNAVAILABLE

    if sec >= 1.0:
        scaled = sec
        unit = "s"
    elif sec >= 0.001:
        scaled = sec * 1000.0
        unit = "ms"
        if round(scaled, 2) >= 1000.0:
            scaled = sec
            unit = "s"
    else:
        scaled = sec * 1_000_000.0
        unit = "µs"
        if round(scaled, 2) >= 1000.0:
            scaled = sec * 1000.0
            unit = "ms"

    formatted_num = f"{scaled:.2f}".rstrip("0").rstrip(".")
    if formatted_num in ("", "-0"):
        formatted_num = "0"
    return f"{formatted_num} {unit}"


def format_fits_metadata(info: ImageInfo) -> str:
    """Teks ringkasan metadata ilmiah (FITS, Camera RAW, atau SER), atau '-' bila bukan ketiganya."""
    if info.fits_header is not None:
        return info.fits_header.summary_text()
    if info.raw_metadata is not None:
        return info.raw_metadata.summary_text()
    if info.ser_metadata is not None:
        return info.ser_metadata.summary_text()
    return EMPTY_VALUE


def _read_fits_header_cards_readonly(
    path: Path,
    hdu_index: int,
) -> tuple[dict[str, str], list[tuple[str, str, str]]]:
    """Membaca kartu header FITS secara *read-only* untuk tampilan GUI terstruktur & Header Lengkap.

    Tidak mengubah ``fits_reader.py`` maupun berkas FITS sumber, dan tidak memuat
    array piksel gambar.

    Returns:
        (keyword_dict, cards_list)
        - ``keyword_dict``: peta keyword -> nilai string asli (tanpa hilangnya presisi).
        - ``cards_list``: daftar ``(keyword, value_str, comment_str)`` sesuai urutan asli.
    """
    from astropy.io import fits

    kw_map: dict[str, str] = {}
    cards_out: list[tuple[str, str, str]] = []
    try:
        with fits.open(
            path,
            mode="readonly",
            memmap=False,
            do_not_scale_image_data=True,
        ) as hdul:
            if 0 <= hdu_index < len(hdul):
                hdr = hdul[hdu_index].header
            else:
                hdr = hdul[0].header

            for card in hdr.cards:
                key = str(card.keyword or "").strip()
                try:
                    val = card.value
                except Exception:
                    val = ""
                comment = str(card.comment or "").strip()

                if val is None or isinstance(val, fits.Undefined):
                    val_str = ""
                elif isinstance(val, bool):
                    val_str = "T" if val else "F"
                else:
                    val_str = str(val)

                if key and key not in ("COMMENT", "HISTORY", "END") and val_str != "":
                    if key not in kw_map:
                        kw_map[key] = val_str

                if key or val_str or comment:
                    cards_out.append((key or "(BLANK)", val_str, comment))
    except Exception:
        return kw_map, cards_out

    return kw_map, cards_out


class MainWindow(QMainWindow):
    """Jendela utama aplikasi HILALONE."""

    def __init__(self, startup_t0: float | None = None) -> None:
        super().__init__()
        self._startup_t0: float = startup_t0 if startup_t0 is not None else time.perf_counter()
        self._first_paint_logged: bool = False
        self._is_dwm_cloaked: bool = False
        self._win32_bg_brush: int = 0
        self.setWindowTitle(f"{APP_NAME} – {APP_SUBTITLE}")
        app_icon = get_app_icon()
        if not app_icon.isNull():
            self.setWindowIcon(app_icon)
        # Ukuran awal standar yang proporsional (~1100x640 terpusat) & responsif di semua layar laptop
        self.setMinimumSize(940, 580)
        if "PYTEST_CURRENT_TEST" in os.environ:
            self.resize(1366, 768)
        else:
            from PySide6.QtGui import QGuiApplication

            screen = QGuiApplication.primaryScreen()
            if screen is not None:
                avail = screen.availableGeometry()
                init_w = min(avail.width() - 40, 1100)
                init_h = min(avail.height() - 40, 640)
                init_w = max(940, init_w)
                init_h = max(580, init_h)
                self.resize(init_w, init_h)
                self.move(
                    avail.x() + max(0, (avail.width() - init_w) // 2),
                    avail.y() + max(0, (avail.height() - init_h) // 2),
                )
            else:
                self.resize(1100, 640)
        self._last_dir: str = str(Path.home())
        self._info_keys: dict[str, QLabel] = {}
        self._info_values: dict[str, QLabel] = {}
        self._proc_keys: dict[str, QLabel] = {}
        self._proc_values: dict[str, QLabel] = {}
        self._full_fits_card_widgets: list[QWidget] = []
        self._full_fits_card_count: int = 0
        self.sequence_manager = SequenceManager()
        self._updating_combo: bool = False
        self._stacking_worker: StackingWorker | None = None
        self._last_stacking_result: StackingResult | None = None
        self._pipeline_worker: PipelineWorker | None = None
        self._last_pipeline_result: PipelineResult | None = None
        self._current_protected_roi: ProtectedRegionROI | None = None
        self._preview_mode: PreviewMode = PreviewMode.FINAL_DISPLAY
        self._is_showing_before: bool = False
        self._master_flat_path: Path | None = None
        self._loaded_master_flat: LoadedMasterFlat | None = None
        self._last_calibrated_frames: list[np.ndarray] | None = None
        self._last_allow_exclude_invalid: bool = False
        self._cancel_requested_by_ui: bool = False
        self._current_file_name: str = ""
        self._current_info: ImageInfo | None = None
        self.state_manager = ProcessingStateManager(parent=self)
        self.state_manager.state_changed.connect(self._on_processing_state_changed)

        # Logging, Storage terpusat berbasis sumber, Theme, Metadata, & Windows baru
        self.storage_manager = get_source_directory_manager()
        self.log_manager = LogManager(self)
        set_active_logger(self.log_manager)
        self._is_night_vision: bool = False
        self._curve_applied_in_session: bool = False
        self._active_pipeline_run_id: str | None = None
        self._active_pipeline_user_excluded: int = 0
        self._active_stacking_run_id: str | None = None
        self._custom_metadata: dict[str, tuple[str, str]] = {}
        self._selected_frame_indices: list[int] = []
        self.histogram_window: HistogramWindow | None = None
        self.curves_window: CurvesWindow | None = None
        self.quantitative_window: Any = None
        self.info_dialog: ImageInformationDialog | None = None
        self.about_dialog: AboutDialog | None = None
        self.update_dialog: UpdateDialog | None = None
        self.update_notification_dialog: UpdateNotificationDialog | None = None
        self._update_worker: UpdateWorker | None = None
        self._update_prefs: UpdatePreferences = UpdatePreferences()
        self._update_config_path: Path | None = None
        self._is_frozen_checker: Callable[[], bool] = lambda: bool(
            getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")
        )
        self._now_provider: Callable[[], datetime] = utc_now
        self._auto_check_func: Any = None
        self._update_check_is_automatic: bool = False
        self._startup_timer_scheduled: bool = False
        self._startup_update_delay_ms: int = AUTO_UPDATE_STARTUP_DELAY_MS
        self._is_closing: bool = False
        self._was_closed: bool = False
        self._startup_update_timer = QTimer(self)
        self._startup_update_timer.setSingleShot(True)
        self._startup_update_timer.setInterval(self._startup_update_delay_ms)
        self._startup_update_timer.timeout.connect(self._on_startup_update_timer_timeout)
        self._reminder_update_timer = QTimer(self)
        self._reminder_update_timer.setSingleShot(True)
        self._reminder_update_timer.timeout.connect(self._on_reminder_update_timer_timeout)
        self._curves_backup_qimage: Any = None
        self._curves_backup_scientific_data: np.ndarray | None = None
        self._active_original_qimage: Any = None
        self._original_unprocessed_qimage: Any = None
        self._on_the_fly_previews: dict[PreviewMode, Any] = {}
        self._on_the_fly_preview_arrays: dict[PreviewMode, np.ndarray] = {}

        # State Automatic Hilal Detection (AHD ALPHA) dengan cache LRU persisten
        # Catatan performa startup: model YOLO11n tidak dimuat saat __init__ (lazy load on demand)
        self._ahd_enabled: bool = False
        self._ahd_status: AhdStatus = AhdStatus.OFF
        self._ahd_params: AhdInferenceParams = load_default_ahd_params()
        self._ahd_cache: AhdInferenceCache = AhdInferenceCache(max_entries=128)
        self._ahd_detector: AhdDetector | None = None
        self._ahd_worker: AhdWorker | None = None
        self._stale_ahd_workers: list[AhdWorker] = []
        self._active_ahd_key_str: str | None = None
        self._active_ahd_error: str | None = None
        self._ahd_view_d4: tuple[int, bool] = (0, False)
        self._ahd_viewing_layer: str = "INPUT"
        self._ahd_stacking_rev_counter: int = 0
        self._ahd_pipeline_rev_counter: int = 0
        self._ahd_curves_rev_counter: int = 0
        self._ahd_curves_active: bool = False
        self._active_source_subindex_tag: str = ""
        self._active_raw_scientific_data: np.ndarray | None = None
        self._active_demosaiced_rgb: np.ndarray | None = None
        self._active_is_cfa_mosaic: bool = False
        self._active_cfa_pattern_str: str | None = None

        self._load_user_preferences(apply_theme=False)
        self._build_ui()
        self.viewer.roi_selected.connect(self._on_roi_selected_from_viewer)
        self.viewer.zoom_changed.connect(self._on_viewer_zoom_changed)
        self.viewer.pixel_hovered.connect(self._on_viewer_pixel_hovered)
        self.viewer.image_changed.connect(self._refresh_image_toolbar_state)
        if self._is_night_vision:
            app = QApplication.instance()
            if app is not None and not app.styleSheet():
                app.setStyleSheet(get_theme_stylesheet(ThemeMode.NIGHT_VISION_RED))
            self.btn_quick_night_vision.blockSignals(True)
            self.btn_quick_night_vision.setChecked(True)
            self.btn_quick_night_vision.blockSignals(False)
            if hasattr(self, "act_night_vision"):
                self.act_night_vision.blockSignals(True)
                self.act_night_vision.setChecked(True)
                self.act_night_vision.blockSignals(False)
        self._apply_theme_to_widgets(self._is_night_vision, initial_startup=True)
        self.close_image()
        if self.centralWidget() is not None and self.centralWidget().layout() is not None:
            self.centralWidget().layout().activate()
        self._position_top_toolbar_separators()
        self._post_startup_bg_done: bool = False
        if "PYTEST_CURRENT_TEST" in os.environ:
            self.run_post_startup_background_init()

    def run_post_startup_background_init(self) -> None:
        """Menjalankan inisialisasi ringan pasca-tampilan (setelah first paint) agar startup utama tetap instan."""
        if self._post_startup_bg_done:
            return
        self._post_startup_bg_done = True
        self.log_manager.log_application_startup()
        if "PYTEST_CURRENT_TEST" not in os.environ:
            import threading

            def _prewarm_numpy() -> None:
                try:
                    import numpy  # noqa: F401
                except Exception:
                    pass

            threading.Thread(target=_prewarm_numpy, name="hilalone-prewarm", daemon=True).start()

    def _preferences_enabled(self) -> bool:
        """Menghindari pembacaan/penulisan config desktop global saat pengujian pytest berjalan."""
        return "PYTEST_CURRENT_TEST" not in os.environ

    def _load_user_preferences(
        self,
        config_path: Path | None = None,
        *,
        apply_theme: bool = True,
    ) -> None:
        """Memuat preferensi pengguna (tema, direktori, & update) dari folder lokal Windows."""
        effective_cfg = config_path if config_path is not None else self._update_config_path
        if effective_cfg is None and not self._preferences_enabled():
            return
        try:
            self._update_prefs = load_update_preferences(effective_cfg)
            if hasattr(self, "act_auto_update_check"):
                self.act_auto_update_check.blockSignals(True)
                self.act_auto_update_check.setChecked(self._update_prefs.auto_update_check_enabled)
                self.act_auto_update_check.blockSignals(False)
            cfg = effective_cfg if effective_cfg is not None else get_user_config_path()
            if not cfg.exists():
                return
            settings = QSettings(str(cfg), QSettings.Format.IniFormat)
            saved_dir = str(settings.value("ui/last_dir", "") or "").strip()
            if saved_dir and Path(saved_dir).is_dir():
                self._last_dir = saved_dir
            night_raw = settings.value("ui/night_vision", False)
            night_active = (
                night_raw
                if isinstance(night_raw, bool)
                else str(night_raw).strip().lower() in {"1", "true", "yes", "on"}
            )
            if apply_theme:
                if night_active != self._is_night_vision:
                    self.toggle_night_vision_theme(night_active, persist=False)
            else:
                self._is_night_vision = night_active
        except Exception:
            pass

    def _save_user_preferences(self, config_path: Path | None = None) -> None:
        """Menyimpan preferensi tema, direktori kerja, & update ke folder konfigurasi."""
        effective_cfg = config_path if config_path is not None else self._update_config_path
        if effective_cfg is None and not self._preferences_enabled():
            return
        try:
            cfg = effective_cfg if effective_cfg is not None else get_user_config_path()
            cfg.parent.mkdir(parents=True, exist_ok=True)
            settings = QSettings(str(cfg), QSettings.Format.IniFormat)
            settings.setValue("ui/night_vision", bool(self._is_night_vision))
            settings.setValue("ui/last_dir", str(self._last_dir))
            if not self.isMaximized() and self.width() >= 800 and self.height() >= 560:
                settings.setValue("ui/window_width", int(self.width()))
                settings.setValue("ui/window_height", int(self.height()))
            settings.sync()
            save_update_preferences(self._update_prefs, cfg)
        except Exception:
            pass

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(8, 4, 8, 4)
        root.setSpacing(6)

        # 1. Compact Icon-Only Command Toolbar (tanpa logo kiri, dengan jarak bersih ke garis bawah)
        root.addLayout(self._build_header())
        line = QFrame()
        line.setObjectName("headerLine")
        line.setFrameShape(QFrame.Shape.NoFrame)
        root.addWidget(line)

        # 2. Tiga Panel Utama Sejajar (Panel A: Open Image, Panel B: Frame List, Panel C: Image Information)
        self.top_panels_widget = QWidget()
        self.top_panels_widget.setObjectName("topPanelsContainer")
        top_panels_row = QHBoxLayout(self.top_panels_widget)
        top_panels_row.setContentsMargins(0, 0, 0, 0)
        top_panels_row.setSpacing(10)

        self.panel_a = OpenImagePanel(self)
        self.panel_b = FrameListPanel(self)
        self.panel_c = ImageInfoPanel(self)

        top_panels_row.addWidget(self.panel_a, 2)
        top_panels_row.addWidget(self.panel_b, 5)
        top_panels_row.addWidget(self.panel_c, 3)
        root.addWidget(self.top_panels_widget)

        # Sembunyikan Panel A, B, C secara default agar area kerja utama bersih dan lapang
        self.top_panels_widget.setVisible(False)
        self.panel_a.setVisible(False)
        self.panel_b.setVisible(False)
        self.panel_c.setVisible(False)

        # Sambungkan sinyal Panel A (impor) & referensi tombol kompatibilitas
        self.open_button = self.panel_a.btn_open_single
        self.open_multi_button = self.panel_a.btn_open_multi
        self.open_folder_button = self.panel_a.btn_open_folder
        self.open_video_button = self.panel_a.btn_open_video
        self.open_ser_button = self.panel_a.btn_open_ser
        self.close_button = self.panel_a.btn_close

        self.open_button.clicked.connect(self.open_image_dialog)
        self.open_multi_button.clicked.connect(self.open_multiple_images_dialog)
        self.open_folder_button.clicked.connect(self.open_folder_sequence_dialog)
        self.open_video_button.clicked.connect(self.open_video_dialog)
        self.open_ser_button.clicked.connect(self.open_ser_dialog)
        self.close_button.clicked.connect(self.close_image)

        # Sambungkan sinyal Panel B & C
        self.panel_b.frame_activated.connect(self._on_frame_list_activated)
        self.panel_b.selection_changed.connect(self._on_frame_selection_changed)
        self.panel_c.open_dialog_requested.connect(self.open_image_information_dialog)

        # Komponen navigasi bar kompatibilitas (hidden / background sync)
        self.nav_bar = self._build_sequence_nav_bar()
        self.nav_bar.setVisible(False)

        # 3. Main Workspace Body (Viewer + Minimal Processing Sidebar)
        self.main_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.main_splitter.setChildrenCollapsible(False)
        self.main_splitter.setHandleWidth(2)
        main_splitter = self.main_splitter

        viewer_column = QWidget()
        v_col_layout = QVBoxLayout(viewer_column)
        v_col_layout.setContentsMargins(0, 0, 0, 0)
        v_col_layout.setSpacing(6)

        self.viewer = ImageViewer()
        self.image_action_toolbar = self._build_image_action_toolbar()
        v_col_layout.addWidget(self.viewer, 1)
        v_col_layout.addWidget(self.image_action_toolbar, 0)

        main_splitter.addWidget(viewer_column)
        self.info_panel_widget = self._build_info_panel()
        main_splitter.addWidget(self.info_panel_widget)
        main_splitter.setStretchFactor(0, 72)
        main_splitter.setStretchFactor(1, 28)
        main_splitter.setSizes([max(620, self.width() - 390), 390])

        root.addWidget(main_splitter, 1)

        # 4. Console / Processing Log Panel di bagian bawah (tertutup secara default agar ruang viewer lega)
        self.console_panel = ConsoleLogPanel(self.log_manager, parent=self)
        self.console_panel.setVisible(False)
        self.console_panel.toggle_hide_btn.clicked.connect(lambda: self.toggle_console_panel(False))
        root.addWidget(self.console_panel, 0)

        self._setup_status_bar()
        self._build_menu_bar()

    def _build_menu_bar(self) -> None:
        """Membangun Top Navigation Bar dengan menu dropdown ala Siril."""
        menu_bar = self.menuBar()
        menu_bar.clear()

        # 1. Menu OPEN IMAGE / FILE
        menu_open = menu_bar.addMenu("Open Image")

        act_single = menu_open.addAction("Open Single Image...")
        act_single.setShortcut("Ctrl+O")
        act_single.triggered.connect(self.open_image_dialog)

        act_multi = menu_open.addAction("Multiple Images...")
        act_multi.setShortcut("Ctrl+M")
        act_multi.triggered.connect(self.open_multiple_images_dialog)

        act_folder = menu_open.addAction("Open Folder Sequence...")
        act_folder.triggered.connect(self.open_folder_sequence_dialog)

        act_video = menu_open.addAction("Open Video (.AVI, .MP4, .MOV)...")
        act_video.triggered.connect(self.open_video_dialog)

        act_ser = menu_open.addAction("Open SER Astronomy Video...")
        act_ser.triggered.connect(self.open_ser_dialog)

        menu_open.addSeparator()
        self.act_open_source_folder = menu_open.addAction("Buka Folder Sumber && Hasil")
        self.act_open_source_folder.setToolTip("Buka folder sumber dan hasil penyimpanan.")
        self.act_open_source_folder.setEnabled(False)
        self.act_open_source_folder.triggered.connect(self.open_active_source_folder)

        menu_open.addSeparator()
        act_close = menu_open.addAction("Close Image")
        act_close.setShortcut("Ctrl+W")
        act_close.triggered.connect(self.close_image)

        menu_open.addSeparator()
        act_exit = menu_open.addAction("Keluar")
        act_exit.setShortcut("Ctrl+Q")
        act_exit.triggered.connect(self.close)

        # 2. Menu IMAGE PROCESSING
        menu_proc = menu_bar.addMenu("Image Processing")

        act_auto = menu_proc.addAction("Mulai Pemrosesan Otomatis")
        act_auto.triggered.connect(self._on_start_auto_process_clicked)

        menu_proc.addSeparator()

        act_flat_info = menu_proc.addAction("Informasi Kalibrasi Flat-Field...")
        act_flat_info.triggered.connect(self.show_flat_info_dialog)

        act_proc_curves = menu_proc.addAction("Transformasi Kurva (Curves Adjustment)...")
        act_proc_curves.triggered.connect(self.open_curves_window)

        # 3. Menu TOOLS
        menu_tools = menu_bar.addMenu("Tools")

        act_info_dlg = menu_tools.addAction("Image Information && Metadata Editor (FITS Header)...")
        act_info_dlg.setShortcut("F2")
        act_info_dlg.triggered.connect(self.open_image_information_dialog)

        act_hist = menu_tools.addAction("Histogram && Image Statistics...")
        act_hist.setShortcut("F3")
        act_hist.triggered.connect(self.open_histogram_window)

        act_curves = menu_tools.addAction("Kurva / Curves Transformation...")
        act_curves.setShortcut("F4")
        act_curves.triggered.connect(self.open_curves_window)

        self.act_console_log = menu_tools.addAction("Console / Processing Log")
        self.act_console_log.setShortcut("F5")
        self.act_console_log.setCheckable(True)
        self.act_console_log.setChecked(False)
        self.act_console_log.triggered.connect(self.toggle_console_panel)

        self.act_quantitative_analysis = menu_tools.addAction("Quantitative Hilal Analysis (Phase 1–3)...")
        self.act_quantitative_analysis.setShortcut("F6")
        self.act_quantitative_analysis.triggered.connect(self.open_quantitative_analysis_window)

        menu_tools.addSeparator()

        self.act_night_vision = menu_tools.addAction("Night Vision Red Theme")
        self.act_night_vision.setCheckable(True)
        self.act_night_vision.setChecked(False)
        self.act_night_vision.triggered.connect(self.toggle_night_vision_theme)

        # 4. Menu VIEW
        menu_view = menu_bar.addMenu("View")

        act_fit = menu_view.addAction("Fit the Image")
        act_fit.triggered.connect(self.viewer.fit_to_viewport)

        act_1to1 = menu_view.addAction("Original Size (1:1)")
        act_1to1.triggered.connect(self.viewer.set_original_size)

        act_zin = menu_view.addAction("Zoom In")
        act_zin.setShortcut("Ctrl++")
        act_zin.triggered.connect(lambda: self.viewer.zoom_in())

        act_zout = menu_view.addAction("Zoom Out")
        act_zout.setShortcut("Ctrl+-")
        act_zout.triggered.connect(lambda: self.viewer.zoom_out())

        menu_view.addSeparator()

        act_rot_ccw = menu_view.addAction("Rotate 90° CCW (Berlawanan Jarum Jam)")
        act_rot_ccw.triggered.connect(self.rotate_image_ccw)

        act_rot_cw = menu_view.addAction("Rotate 90° CW (Searah Jarum Jam)")
        act_rot_cw.triggered.connect(self.rotate_image_cw)

        act_flip_h = menu_view.addAction("Flip Horizontal (Balik Kiri-Kanan)")
        act_flip_h.triggered.connect(self.flip_image_horizontal)

        act_flip_v = menu_view.addAction("Flip Vertical (Balik Atas-Bawah)")
        act_flip_v.triggered.connect(self.flip_image_vertical)

        menu_view.addSeparator()
        self.act_toggle_top_panels = menu_view.addAction("Tampilkan Panel Input (Panel A, B, C)")
        self.act_toggle_top_panels.setCheckable(True)
        self.act_toggle_top_panels.setChecked(False)
        self.act_toggle_top_panels.toggled.connect(self._set_top_panels_visible)

        self.act_toggle_console = menu_view.addAction("Tampilkan Console / Log")
        self.act_toggle_console.setCheckable(True)
        self.act_toggle_console.setChecked(False)
        self.act_toggle_console.triggered.connect(self.toggle_console_panel)

        self.act_toggle_info_panel = menu_view.addAction("Panel Informasi && Pemrosesan")
        self.act_toggle_info_panel.setShortcut("F8")
        self.act_toggle_info_panel.setCheckable(True)
        self.act_toggle_info_panel.setChecked(True)
        self.act_toggle_info_panel.triggered.connect(self.toggle_info_panel)

        menu_view.addSeparator()
        act_reset_layout = menu_view.addAction("Reset Layout Jendela")
        act_reset_layout.triggered.connect(lambda: self.resize(1366, 768))

        # 5. Menu HELP
        menu_help = menu_bar.addMenu("Help")

        self.act_check_updates = menu_help.addAction("Check for Updates...")
        self.act_check_updates.triggered.connect(self.check_for_updates_interactive)

        self.act_auto_update_check = menu_help.addAction("Automatic Update Check")
        self.act_auto_update_check.setCheckable(True)
        self.act_auto_update_check.setChecked(self._update_prefs.auto_update_check_enabled)
        self.act_auto_update_check.triggered.connect(self.toggle_automatic_update_check)

        menu_help.addSeparator()

        self.act_report_issue = menu_help.addAction("Report an Issue...")
        self.act_report_issue.triggered.connect(self.open_report_issue_page)

        menu_help.addSeparator()

        self.act_about_hilalone = menu_help.addAction("About HILALONE...")
        self.act_about_hilalone.triggered.connect(self.show_about_dialog)

    def _set_top_panels_visible(self, visible: bool) -> None:
        """Menampilkan atau menyembunyikan kontainer Panel A, B, C."""
        if hasattr(self, "top_panels_widget"):
            self.top_panels_widget.setVisible(visible)
        if hasattr(self, "panel_a"):
            self.panel_a.setVisible(visible)
        if hasattr(self, "panel_b"):
            self.panel_b.setVisible(visible)
        if hasattr(self, "panel_c"):
            self.panel_c.setVisible(visible)
        if hasattr(self, "act_toggle_top_panels"):
            self.act_toggle_top_panels.blockSignals(True)
            self.act_toggle_top_panels.setChecked(visible)
            self.act_toggle_top_panels.blockSignals(False)

    def _build_header(self) -> QHBoxLayout:
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 4, 0, 6)
        header_layout.setSpacing(5)

        # Logo & teks brand disembunyikan dari workspace agar baris atas bersih & lega
        self.logo_label = QLabel()
        self.logo_label.setObjectName("headerLogo")
        logo_pixmap = get_header_logo_pixmap(target_height=22)
        if not logo_pixmap.isNull():
            self.logo_label.setPixmap(logo_pixmap)
            self.logo_label.setFixedSize(logo_pixmap.size())
            self.logo_label.setScaledContents(False)
        self.logo_label.setVisible(False)

        self.title_label = QLabel(APP_NAME)
        self.title_label.setObjectName("headerTitle")
        self.title_label.setVisible(False)
        self.subtitle_label = QLabel(APP_SUBTITLE)
        self.subtitle_label.setObjectName("headerSubtitle")
        self.subtitle_label.setVisible(False)

        header_layout.addStretch(1)

        # =====================================================================
        # TOOLBAR ATAS (8 Ikon Terkelompok: Tema | AHD | Analisis & Log | Suite)
        # =====================================================================
        # Grup 1: Mode Observasi (Night Vision)
        self.btn_quick_night_vision = QPushButton("")
        self.btn_quick_night_vision.setObjectName("secondaryButton")
        self.btn_quick_night_vision.setIcon(create_vector_icon("moon", size=18))
        self.btn_quick_night_vision.setIconSize(QSize(18, 18))
        self.btn_quick_night_vision.setCheckable(True)
        self.btn_quick_night_vision.setChecked(False)
        self.btn_quick_night_vision.setFixedSize(34, 34)
        self.btn_quick_night_vision.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_quick_night_vision.setToolTip(
            "Night Vision Red — Mode tampilan merah rendah silau untuk observasi malam."
        )
        self.btn_quick_night_vision.setStatusTip(self.btn_quick_night_vision.toolTip())
        self.btn_quick_night_vision.setAccessibleName("Night Vision Red")
        self.btn_quick_night_vision.setAccessibleDescription("Aktifkan atau nonaktifkan tema Night Vision Red.")
        self.btn_quick_night_vision.clicked.connect(self.toggle_night_vision_theme)
        header_layout.addWidget(self.btn_quick_night_vision)

        # Grup 2: Automatic Hilal Detection (AHD + Confidence)
        # Lebar total 46px dengan margin-left 12px menjaga kotak visual 34x34 & kontrak indeks header_layout
        self.btn_quick_ahd = QPushButton("")
        self.btn_quick_ahd.setObjectName("ahdToggleButton")
        self.btn_quick_ahd.setIcon(create_vector_icon("crosshair", size=18))
        self.btn_quick_ahd.setIconSize(QSize(18, 18))
        self.btn_quick_ahd.setCheckable(True)
        self.btn_quick_ahd.setChecked(False)
        self.btn_quick_ahd.setFixedSize(46, 34)
        self.btn_quick_ahd.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_quick_ahd.setProperty("ahdState", "off")
        self.btn_quick_ahd.setToolTip(AHD_TOOLTIP_TEXT)
        self.btn_quick_ahd.setStatusTip("Automatic Hilal Detection — Aktifkan atau nonaktifkan deteksi hilal otomatis.")
        self.btn_quick_ahd.setAccessibleName("Automatic Hilal Detection")
        self.btn_quick_ahd.setAccessibleDescription("Aktifkan atau nonaktifkan deteksi hilal otomatis YOLO11n.")
        self.btn_quick_ahd.clicked.connect(self._on_ahd_toggle_clicked)
        header_layout.addWidget(self.btn_quick_ahd)

        self.btn_ahd_conf = QToolButton()
        self.btn_ahd_conf.setObjectName("ahdConfButton")
        self.btn_ahd_conf.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.btn_ahd_conf.setIcon(create_vector_icon("sliders", size=18))
        self.btn_ahd_conf.setIconSize(QSize(18, 18))
        self.btn_ahd_conf.setFixedSize(34, 34)
        self.btn_ahd_conf.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_ahd_conf.setAccessibleName("Pengaturan Mode dan Confidence AHD")
        self.btn_ahd_conf.setAccessibleDescription("Pilih mode pemindaian AHD (Standard/Deep Scan) dan ambang confidence.")
        self.btn_ahd_conf.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._ahd_conf_menu = QMenu(self)
        self._ahd_conf_menu.addSection("Mode Pemindaian AHD")
        self._ahd_mode_actions: dict[str, QAction] = {}
        for mode_val, mode_label in AHD_SCAN_MODE_PRESETS:
            m_act = QAction(mode_label, self)
            m_act.setCheckable(True)
            m_act.setData(str(mode_val))
            m_act.triggered.connect(lambda _checked=False, m=str(mode_val): self.set_ahd_scan_mode(m))
            self._ahd_conf_menu.addAction(m_act)
            self._ahd_mode_actions[str(mode_val)] = m_act
        self._ahd_conf_menu.addSeparator()
        self._ahd_conf_menu.addSection("Ambang Confidence")
        self._ahd_conf_actions: dict[float, QAction] = {}
        for preset_val, preset_label in AHD_CONFIDENCE_PRESETS:
            act = QAction(preset_label, self)
            act.setCheckable(True)
            act.setData(float(preset_val))
            act.triggered.connect(lambda _checked=False, v=float(preset_val): self.set_ahd_confidence_threshold(v))
            self._ahd_conf_menu.addAction(act)
            self._ahd_conf_actions[float(preset_val)] = act
        self.btn_ahd_conf.setMenu(self._ahd_conf_menu)
        self._refresh_ahd_conf_indicator()
        header_layout.addWidget(self.btn_ahd_conf)

        # Grup 3: Analisis & Inspeksi Citra (Histogram, Kurva, Info Citra, Console Log)
        self.btn_quick_histogram = QPushButton("")
        self.btn_quick_histogram.setObjectName("secondaryButton")
        self.btn_quick_histogram.setIcon(create_vector_icon("bar-chart-2", size=18))
        self.btn_quick_histogram.setIconSize(QSize(18, 18))
        self.btn_quick_histogram.setFixedSize(46, 34)
        self.btn_quick_histogram.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_quick_histogram.setToolTip("Histogram & Statistik Citra — Distribusi intensitas RGB/Mono. [F3]")
        self.btn_quick_histogram.setStatusTip(self.btn_quick_histogram.toolTip())
        self.btn_quick_histogram.setAccessibleName("Histogram dan Statistik Citra")
        self.btn_quick_histogram.setAccessibleDescription("Buka jendela analisis Histogram dan Statistik Citra.")
        self.btn_quick_histogram.clicked.connect(self.open_histogram_window)
        header_layout.addWidget(self.btn_quick_histogram)

        self.btn_quick_curves = QPushButton("")
        self.btn_quick_curves.setObjectName("secondaryButton")
        self.btn_quick_curves.setIcon(create_vector_icon("trending-up", size=18))
        self.btn_quick_curves.setIconSize(QSize(18, 18))
        self.btn_quick_curves.setFixedSize(34, 34)
        self.btn_quick_curves.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_quick_curves.setToolTip("Transformasi Kurva — Penyesuaian kontras & kanal R/G/B interaktif. [F4]")
        self.btn_quick_curves.setStatusTip(self.btn_quick_curves.toolTip())
        self.btn_quick_curves.setAccessibleName("Transformasi Kurva")
        self.btn_quick_curves.setAccessibleDescription("Buka jendela Transformasi Kurva non-destruktif.")
        self.btn_quick_curves.clicked.connect(self.open_curves_window)
        header_layout.addWidget(self.btn_quick_curves)

        self.btn_quick_info = QPushButton("")
        self.btn_quick_info.setObjectName("secondaryButton")
        self.btn_quick_info.setIcon(create_vector_icon("info", size=18))
        self.btn_quick_info.setIconSize(QSize(18, 18))
        self.btn_quick_info.setFixedSize(34, 34)
        self.btn_quick_info.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_quick_info.setToolTip("Informasi Citra & Metadata FITS — Buka Property Inspector. [F2]")
        self.btn_quick_info.setStatusTip(self.btn_quick_info.toolTip())
        self.btn_quick_info.setAccessibleName("Informasi Citra dan Metadata")
        self.btn_quick_info.setAccessibleDescription("Buka Property Inspector Informasi Citra dan Header FITS.")
        self.btn_quick_info.clicked.connect(self.open_image_information_dialog)
        header_layout.addWidget(self.btn_quick_info)

        self.btn_quick_console = QPushButton("")
        self.btn_quick_console.setObjectName("secondaryButton")
        self.btn_quick_console.setIcon(create_vector_icon("terminal", size=18))
        self.btn_quick_console.setIconSize(QSize(18, 18))
        self.btn_quick_console.setCheckable(True)
        self.btn_quick_console.setChecked(False)
        self.btn_quick_console.setFixedSize(34, 34)
        self.btn_quick_console.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_quick_console.setToolTip("Console Processing Log — Tampilkan atau sembunyikan log ilmiah. [F5]")
        self.btn_quick_console.setStatusTip(self.btn_quick_console.toolTip())
        self.btn_quick_console.setAccessibleName("Console Processing Log")
        self.btn_quick_console.setAccessibleDescription("Tampilkan atau sembunyikan panel Scientific Processing Log.")
        self.btn_quick_console.clicked.connect(self.toggle_console_panel)
        header_layout.addWidget(self.btn_quick_console)

        # Separator tipis sebelum Grup 4 (Quantitative Analysis Suite)
        self._top_sep_quant = QFrame()
        self._top_sep_quant.setFrameShape(QFrame.Shape.VLine)
        self._top_sep_quant.setFixedSize(1, 20)
        header_layout.addSpacing(4)
        header_layout.addWidget(self._top_sep_quant)
        header_layout.addSpacing(4)

        # Grup 4: Suite Analisis Kuantitatif (Phase 1-3)
        self.btn_quick_quantitative = QPushButton("")
        self.btn_quick_quantitative.setObjectName("secondaryButton")
        self.btn_quick_quantitative.setIcon(create_vector_icon("quantitative", size=18))
        self.btn_quick_quantitative.setIconSize(QSize(18, 18))
        self.btn_quick_quantitative.setFixedSize(34, 34)
        self.btn_quick_quantitative.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_quick_quantitative.setToolTip(
            "Quantitative Hilal Analysis — Buka workspace Fotometri, Morfometri, dan Geometri 180°. [F6]"
        )
        self.btn_quick_quantitative.setStatusTip(self.btn_quick_quantitative.toolTip())
        self.btn_quick_quantitative.setAccessibleName("Quantitative Hilal Analysis")
        self.btn_quick_quantitative.setAccessibleDescription(
            "Buka workspace Quantitative Hilal Analysis (Phase 1 Fotometri, Phase 2 Morfometri, Phase 3 Geometri)."
        )
        self.btn_quick_quantitative.clicked.connect(self.open_quantitative_analysis_window)
        header_layout.addWidget(self.btn_quick_quantitative)

        # Separator vertikal tipis non-intrusif di antara Grup 1|2 dan Grup 2|3
        self._top_sep_1 = QFrame(self.centralWidget())
        self._top_sep_1.setFixedSize(1, 20)
        self._top_sep_1.hide()
        self._top_sep_2 = QFrame(self.centralWidget())
        self._top_sep_2.setFixedSize(1, 20)
        self._top_sep_2.hide()

        self._apply_top_toolbar_style(self._is_night_vision)
        return header_layout

    def _position_top_toolbar_separators(self) -> None:
        """Menempatkan 2 separator tipis toolbar atas tepat di tengah celah grup tanpa mengubah indeks layout."""
        cw = self.centralWidget()
        if cw is None:
            return
        pairs = (
            (getattr(self, "_top_sep_1", None), getattr(self, "btn_quick_night_vision", None), getattr(self, "btn_quick_ahd", None)),
            (getattr(self, "_top_sep_2", None), getattr(self, "btn_ahd_conf", None), getattr(self, "btn_quick_histogram", None)),
        )
        for sep, left_btn, right_btn in pairs:
            if sep is None or left_btn is None or right_btn is None:
                continue
            if not left_btn.isVisible() or not right_btn.isVisible():
                sep.hide()
                continue
            x_left = left_btn.geometry().right()
            # right_btn memiliki margin-left 12px; pusat visual celah berada di x_left + 8px
            x_mid = x_left + 8
            y_mid = left_btn.geometry().top() + (left_btn.height() - sep.height()) // 2
            sep.move(x_mid, y_mid)
            sep.show()
            sep.raise_()

    def _apply_top_toolbar_style(self, is_night_vision: bool) -> None:
        """Menerapkan gaya hover, active, pressed, disabled, dan separator KHUSUS 8 ikon toolbar atas."""
        if is_night_vision:
            bg, border = "#1A0808", "#3D1414"
            hover_bg, hover_border = "#2D0C0C", "#EF4444"
            press_bg, press_border = "#450A0A", "#F87171"
            checked_bg, checked_border = "#991B1B", "#EF4444"
            dis_bg, dis_border = "#100404", "#280A0A"
            sep_col = "rgba(239, 68, 68, 0.30)"
            quant_border = "#5C1B1B"
        else:
            bg, border = "#111C31", "#1E3150"
            hover_bg, hover_border = "#182947", "#38BDF8"
            press_bg, press_border = "#0C4A6E", "#7DD3FC"
            checked_bg, checked_border = "#0284C7", "#38BDF8"
            dis_bg, dis_border = "#0B1220", "#162238"
            sep_col = "rgba(148, 163, 184, 0.25)"
            quant_border = "#234068"

        def _make_btn_qss(selector: str, margin_left: int = 0, custom_border: str = border, hide_arrow: bool = False) -> str:
            extra = f"{selector}::menu-indicator {{ image: none; width: 0px; }}" if hide_arrow else ""
            return f"""
                {selector} {{
                    background-color: {bg};
                    border: 1px solid {custom_border};
                    border-radius: 6px;
                    padding: 0px;
                    margin-left: {margin_left}px;
                    min-width: 0px;
                    min-height: 32px;
                }}
                {selector}:hover {{
                    background-color: {hover_bg};
                    border: 1px solid {hover_border};
                }}
                {selector}:pressed {{
                    background-color: {press_bg};
                    border: 1px solid {press_border};
                }}
                {selector}:checked {{
                    background-color: {checked_bg};
                    border: 1px solid {checked_border};
                }}
                {selector}:disabled {{
                    background-color: {dis_bg};
                    border: 1px solid {dis_border};
                }}
                {extra}
            """

        if hasattr(self, "btn_quick_night_vision"):
            self.btn_quick_night_vision.setStyleSheet(_make_btn_qss("QPushButton"))
        if hasattr(self, "btn_quick_ahd"):
            self.btn_quick_ahd.setStyleSheet(_make_btn_qss("QPushButton", margin_left=12))
        if hasattr(self, "btn_ahd_conf"):
            self.btn_ahd_conf.setStyleSheet(_make_btn_qss("QToolButton#ahdConfButton", hide_arrow=True))
        if hasattr(self, "btn_quick_histogram"):
            self.btn_quick_histogram.setStyleSheet(_make_btn_qss("QPushButton", margin_left=12))
        if hasattr(self, "btn_quick_curves"):
            self.btn_quick_curves.setStyleSheet(_make_btn_qss("QPushButton"))
        if hasattr(self, "btn_quick_info"):
            self.btn_quick_info.setStyleSheet(_make_btn_qss("QPushButton"))
        if hasattr(self, "btn_quick_console"):
            self.btn_quick_console.setStyleSheet(_make_btn_qss("QPushButton"))
        if hasattr(self, "btn_quick_quantitative"):
            self.btn_quick_quantitative.setStyleSheet(_make_btn_qss("QPushButton", custom_border=quant_border))

        for sep_name in ("_top_sep_1", "_top_sep_2", "_top_sep_quant"):
            sep = getattr(self, sep_name, None)
            if sep is not None:
                sep.setStyleSheet(f"background-color: {sep_col}; border: none;")

    def _build_toolbar(self) -> QHBoxLayout:
        """Toolbar kompatibilitas internal (menggunakan tombol pada Panel A)."""
        layout = QHBoxLayout()
        layout.setSpacing(10)
        if hasattr(self, "panel_a"):
            layout.addWidget(self.panel_a.btn_open_single)
            layout.addWidget(self.panel_a.btn_open_multi)
            layout.addWidget(self.panel_a.btn_open_folder)
            layout.addWidget(self.panel_a.btn_open_video)
            layout.addWidget(self.panel_a.btn_open_ser)
            layout.addWidget(self.panel_a.btn_close)
        layout.addStretch(1)
        return layout

    def _build_sequence_nav_bar(self) -> QWidget:
        self.nav_bar = QWidget()
        layout = QHBoxLayout(self.nav_bar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        lbl = QLabel("Daftar Frame:")
        lbl.setObjectName("infoKey")

        self.prev_frame_button = QPushButton("Sebelumnya")
        self.prev_frame_button.setObjectName("secondaryButton")
        self.prev_frame_button.setIcon(create_vector_icon("chevron-left", size=14))
        self.prev_frame_button.setIconSize(QSize(14, 14))
        self.prev_frame_button.clicked.connect(self.show_previous_frame)

        self.frame_combo = QComboBox()
        self.frame_combo.currentIndexChanged.connect(self._on_frame_combo_changed)

        self.next_frame_button = QPushButton("Berikutnya")
        self.next_frame_button.setObjectName("secondaryButton")
        self.next_frame_button.setIcon(create_vector_icon("chevron-right", size=14))
        self.next_frame_button.setIconSize(QSize(14, 14))
        self.next_frame_button.clicked.connect(self.show_next_frame)

        layout.addWidget(lbl)
        layout.addWidget(self.prev_frame_button)
        layout.addWidget(self.frame_combo, 1)
        layout.addWidget(self.next_frame_button)
        return self.nav_bar

    def _build_image_action_toolbar(self) -> QWidget:
        """Membuat toolbar interaksi gambar (Icon-Only) tepat di bawah area gambar utama."""
        toolbar_frame = QFrame()
        toolbar_frame.setObjectName("imageActionToolbar")
        layout = QHBoxLayout(toolbar_frame)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(6)

        # 1. scan-eye — Hover Magnifier
        self.magnifier_button = QToolButton()
        self.magnifier_button.setProperty("class", "imageActionButton")
        self.magnifier_button.setIcon(create_vector_icon("scan-eye"))
        self.magnifier_button.setIconSize(QSize(20, 20))
        self.magnifier_button.setCheckable(True)
        self.magnifier_button.setToolTip(
            "Hover Magnifier / Kaca Pembesar (Aktifkan loupe interaktif di atas gambar. Klik kanan untuk memilih perbesaran 2×, 4×, 8×)"
        )
        self.magnifier_button.clicked.connect(self._on_magnifier_toggled)

        # Menu konteks / dropdown pilihan perbesaran loupe
        self.magnifier_menu = QMenu(self)
        self.mag_2x_action = self.magnifier_menu.addAction("Perbesaran 2×")
        self.mag_2x_action.setCheckable(True)
        self.mag_2x_action.setChecked(True)
        self.mag_2x_action.triggered.connect(lambda: self._set_magnifier_zoom(2))

        self.mag_4x_action = self.magnifier_menu.addAction("Perbesaran 4×")
        self.mag_4x_action.setCheckable(True)
        self.mag_4x_action.setChecked(False)
        self.mag_4x_action.triggered.connect(lambda: self._set_magnifier_zoom(4))

        self.mag_8x_action = self.magnifier_menu.addAction("Perbesaran 8×")
        self.mag_8x_action.setCheckable(True)
        self.mag_8x_action.setChecked(False)
        self.mag_8x_action.triggered.connect(lambda: self._set_magnifier_zoom(8))

        self.magnifier_button.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.magnifier_button.customContextMenuRequested.connect(
            lambda pos: self.magnifier_menu.exec(self.magnifier_button.mapToGlobal(pos))
        )

        # 2. zoom-out — Zoom Out
        self.zoom_out_button = QToolButton()
        self.zoom_out_button.setProperty("class", "imageActionButton")
        self.zoom_out_button.setIcon(create_vector_icon("zoom-out"))
        self.zoom_out_button.setIconSize(QSize(20, 20))
        self.zoom_out_button.setToolTip("Zoom Out / Perkecil (Klik atau putar mouse wheel ke bawah)")
        self.zoom_out_button.clicked.connect(lambda: self.viewer.zoom_out())

        # 3. zoom-in — Zoom In
        self.zoom_in_button = QToolButton()
        self.zoom_in_button.setProperty("class", "imageActionButton")
        self.zoom_in_button.setIcon(create_vector_icon("zoom-in"))
        self.zoom_in_button.setIconSize(QSize(20, 20))
        self.zoom_in_button.setToolTip("Zoom In / Perbesar (Klik atau putar mouse wheel ke atas)")
        self.zoom_in_button.clicked.connect(lambda: self.viewer.zoom_in())

        # 4. scan — Fit the Image
        self.fit_image_button = QToolButton()
        self.fit_image_button.setProperty("class", "imageActionButton")
        self.fit_image_button.setIcon(create_vector_icon("scan"))
        self.fit_image_button.setIconSize(QSize(20, 20))
        self.fit_image_button.setToolTip(
            "Fit the Image / Sesuaikan ke Jendela (Tampilkan seluruh citra proporsional)"
        )
        self.fit_image_button.clicked.connect(self.viewer.fit_to_viewport)

        # 5. maximize — Original Size / 1:1
        self.original_size_button = QToolButton()
        self.original_size_button.setProperty("class", "imageActionButton")
        self.original_size_button.setIcon(create_vector_icon("maximize"))
        self.original_size_button.setIconSize(QSize(20, 20))
        self.original_size_button.setToolTip(
            "Original Size / Ukuran Asli 1:1 (Pemetaan 1 piksel data ke 1 piksel layar)"
        )
        self.original_size_button.clicked.connect(self.viewer.set_original_size)

        # 6. rotate-ccw — Putar 90° Berlawanan Jarum Jam
        self.rotate_ccw_button = QToolButton()
        self.rotate_ccw_button.setProperty("class", "imageActionButton")
        self.rotate_ccw_button.setIcon(create_vector_icon("rotate-ccw"))
        self.rotate_ccw_button.setIconSize(QSize(20, 20))
        self.rotate_ccw_button.setToolTip("Putar 90° Berlawanan Jarum Jam (Rotate 90° CCW)")
        self.rotate_ccw_button.clicked.connect(self.rotate_image_ccw)

        # 7. rotate-cw — Putar 90° Searah Jarum Jam
        self.rotate_cw_button = QToolButton()
        self.rotate_cw_button.setProperty("class", "imageActionButton")
        self.rotate_cw_button.setIcon(create_vector_icon("rotate-cw"))
        self.rotate_cw_button.setIconSize(QSize(20, 20))
        self.rotate_cw_button.setToolTip("Putar 90° Searah Jarum Jam (Rotate 90° CW)")
        self.rotate_cw_button.clicked.connect(self.rotate_image_cw)

        # 8. flip-horizontal — Balik Horizontal
        self.flip_horizontal_button = QToolButton()
        self.flip_horizontal_button.setProperty("class", "imageActionButton")
        self.flip_horizontal_button.setIcon(create_vector_icon("flip-horizontal"))
        self.flip_horizontal_button.setIconSize(QSize(20, 20))
        self.flip_horizontal_button.setToolTip("Balik Citra Horizontal (Flip Horizontal / Mirror Kiri-Kanan)")
        self.flip_horizontal_button.clicked.connect(self.flip_image_horizontal)

        # 9. flip-vertical — Balik Vertikal
        self.flip_vertical_button = QToolButton()
        self.flip_vertical_button.setProperty("class", "imageActionButton")
        self.flip_vertical_button.setIcon(create_vector_icon("flip-vertical"))
        self.flip_vertical_button.setIconSize(QSize(20, 20))
        self.flip_vertical_button.setToolTip("Balik Citra Vertikal (Flip Vertical / Mirror Atas-Bawah)")
        self.flip_vertical_button.clicked.connect(self.flip_image_vertical)

        # 10. negative-view — Switch Normal & Negative View
        self.negative_view_button = QToolButton()
        self.negative_view_button.setProperty("class", "imageActionButton")
        self.negative_view_button.setIcon(create_vector_icon("negative-view"))
        self.negative_view_button.setIconSize(QSize(20, 20))
        self.negative_view_button.setCheckable(True)
        self.negative_view_button.setChecked(False)
        self.negative_view_button.setToolTip(
            "Switch Normal / Negative View (Balik Tampilan Intensitas Citra)"
        )
        self.negative_view_button.toggled.connect(self._on_negative_view_toggled)

        def _make_tb_sep() -> QFrame:
            sep = QFrame()
            sep.setFixedWidth(1)
            sep.setFixedHeight(20)
            sep.setStyleSheet("background-color: rgba(148, 163, 184, 0.25); margin: 0 3px;")
            return sep

        def _configure_action_a11y(btn: QToolButton, name: str, tooltip: str) -> None:
            btn.setToolTip(tooltip)
            btn.setStatusTip(tooltip)
            btn.setAccessibleName(name)
            btn.setAccessibleDescription(tooltip)
            btn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        _configure_action_a11y(
            self.magnifier_button,
            "Hover Magnifier",
            "Hover Magnifier — Aktifkan kaca pembesar loupe (klik kanan untuk perbesaran 2×, 4×, 8×).",
        )
        _configure_action_a11y(
            self.zoom_out_button,
            "Zoom Out",
            "Zoom Out — Perkecil tampilan citra pada viewer. [Ctrl+-]",
        )
        _configure_action_a11y(
            self.zoom_in_button,
            "Zoom In",
            "Zoom In — Perbesar tampilan citra pada viewer. [Ctrl++]",
        )
        _configure_action_a11y(
            self.fit_image_button,
            "Fit to View",
            "Fit to View — Sesuaikan seluruh citra agar muat proporsional di viewer.",
        )
        _configure_action_a11y(
            self.original_size_button,
            "Ukuran Asli 1:1",
            "Ukuran Asli (1:1) — Tampilkan 1 piksel data sebagai 1 piksel layar.",
        )
        _configure_action_a11y(
            self.rotate_ccw_button,
            "Putar Kiri 90 Derajat",
            "Putar Kiri 90° — Putar tampilan citra berlawanan arah jarum jam (non-destruktif).",
        )
        _configure_action_a11y(
            self.rotate_cw_button,
            "Putar Kanan 90 Derajat",
            "Putar Kanan 90° — Putar tampilan citra searah jarum jam (non-destruktif).",
        )
        _configure_action_a11y(
            self.flip_horizontal_button,
            "Balik Horizontal",
            "Balik Horizontal — Cerminkan tampilan kiri-kanan (non-destruktif).",
        )
        _configure_action_a11y(
            self.flip_vertical_button,
            "Balik Vertikal",
            "Balik Vertikal — Cerminkan tampilan atas-bawah (non-destruktif).",
        )
        _configure_action_a11y(
            self.negative_view_button,
            "Negative View",
            "Negative View — Balik tampilan intensitas citra untuk inspeksi sabit samar.",
        )

        # Grup 1: Inspeksi & Navigasi
        layout.addWidget(self.magnifier_button)
        layout.addWidget(self.zoom_out_button)
        layout.addWidget(self.zoom_in_button)
        layout.addWidget(self.fit_image_button)
        layout.addWidget(self.original_size_button)
        layout.addWidget(_make_tb_sep())
        # Grup 2: Orientasi & Mode Tampilan Citra
        layout.addWidget(self.rotate_ccw_button)
        layout.addWidget(self.rotate_cw_button)
        layout.addWidget(self.flip_horizontal_button)
        layout.addWidget(self.flip_vertical_button)
        layout.addWidget(self.negative_view_button)

        # Grup 3: Preview Layer Selector (dipindahkan dari panel kanan ke Viewer Toolbar)
        layout.addWidget(_make_tb_sep())
        self.preview_layer_button = QToolButton()
        self.preview_layer_button.setObjectName("previewLayerButton")
        self.preview_layer_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.preview_layer_button.setIcon(create_vector_icon("layers", size=15))
        self.preview_layer_button.setIconSize(QSize(15, 15))
        self.preview_layer_button.setText("Final Display")
        self.preview_layer_button.setMinimumHeight(28)
        self.preview_layer_button.setMinimumWidth(104)
        self.preview_layer_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        _configure_action_a11y(
            self.preview_layer_button,
            "Preview Layer Selector",
            "Pilih layer pratinjau citra (Final Display, Enhanced, Linear, Background Model, Original).",
        )

        self._preview_layer_menu = QMenu(self)
        self._preview_layer_actions: dict[str, QAction] = {}
        layer_defs = [
            (PreviewMode.FINAL_DISPLAY.value, "Final Display (Stretch)"),
            (PreviewMode.ENHANCED.value, "Enhanced (CLAHE)"),
            (PreviewMode.BACKGROUND_CORRECTED.value, "Linear (BG Corrected)"),
            (PreviewMode.BACKGROUND_MODEL.value, "Background Model"),
            (PreviewMode.ORIGINAL.value, "Original (Sebelum Proses)"),
        ]
        for mode_val, mode_label in layer_defs:
            act = QAction(mode_label, self)
            act.setCheckable(True)
            act.setData(mode_val)
            act.setChecked(mode_val == PreviewMode.FINAL_DISPLAY.value)
            act.triggered.connect(lambda _c=False, v=mode_val: self._select_preview_layer_from_toolbar(v))
            self._preview_layer_menu.addAction(act)
            self._preview_layer_actions[mode_val] = act

        self._preview_layer_menu.addSeparator()
        self._act_toolbar_before_after = QAction("Before / After (Original)", self)
        self._act_toolbar_before_after.setCheckable(True)
        self._act_toolbar_before_after.setChecked(False)
        self._act_toolbar_before_after.triggered.connect(self._on_toolbar_before_after_triggered)
        self._preview_layer_menu.addAction(self._act_toolbar_before_after)
        self.preview_layer_button.setMenu(self._preview_layer_menu)
        layout.addWidget(self.preview_layer_button)

        layout.addStretch(1)

        # 6. save — Save Result
        self.save_result_action_button = QToolButton()
        self.save_result_action_button.setProperty("class", "imageActionButton")
        self.save_result_action_button.setIcon(create_vector_icon("save"))
        self.save_result_action_button.setIconSize(QSize(20, 20))
        self.save_result_action_button.setToolTip(
            "Save Result / Simpan Hasil (Pilih format Master Linear FITS/TIFF atau Display PNG)"
        )
        self.save_result_action_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)

        self.save_action_menu = QMenu(self)
        self.act_save_linear_fits = self.save_action_menu.addAction("Simpan Master Linear (FITS Float32)...")
        self.act_save_linear_fits.triggered.connect(lambda: self.save_pipeline_result_dialog("LINEAR_FITS"))

        self.act_save_linear_tiff = self.save_action_menu.addAction("Simpan Master Linear (TIFF Float32)...")
        self.act_save_linear_tiff.triggered.connect(lambda: self.save_pipeline_result_dialog("LINEAR_TIFF"))

        self.act_save_enhanced_fits = self.save_action_menu.addAction("Simpan Derived Enhanced (FITS Float32)...")
        self.act_save_enhanced_fits.triggered.connect(lambda: self.save_pipeline_result_dialog("ENHANCED_FITS"))

        self.save_action_menu.addSeparator()
        self.act_save_display_png = self.save_action_menu.addAction("Ekspor Pratinjau Tampilan (PNG)...")
        self.act_save_display_png.triggered.connect(lambda: self.save_pipeline_result_dialog("DISPLAY_PNG"))

        self.save_result_action_button.setMenu(self.save_action_menu)

        # 7. camera — Quick Snapshot
        self.snapshot_button = QToolButton()
        self.snapshot_button.setProperty("class", "imageActionButton")
        self.snapshot_button.setIcon(create_vector_icon("camera"))
        self.snapshot_button.setIconSize(QSize(20, 20))
        self.snapshot_button.setToolTip(
            "Quick Snapshot / Tangkapan Cepat (Simpan tampilan gambar saat ini ke format PNG)"
        )
        self.snapshot_button.clicked.connect(self.take_quick_snapshot)

        _configure_action_a11y(
            self.save_result_action_button,
            "Simpan Hasil Pemrosesan",
            "Simpan Hasil — Simpan Master Linear (FITS/TIFF) atau ekspor pratinjau PNG.",
        )
        _configure_action_a11y(
            self.snapshot_button,
            "Quick Snapshot",
            "Quick Snapshot — Ambil tangkapan tampilan viewer saat ini ke format PNG.",
        )

        # 8. panel-right — Toggle Collapse Panel Informasi Kanan
        self.toggle_info_panel_button = QToolButton()
        self.toggle_info_panel_button.setProperty("class", "imageActionButton")
        self.toggle_info_panel_button.setIcon(create_vector_icon("panel-right", size=20))
        self.toggle_info_panel_button.setIconSize(QSize(20, 20))
        self.toggle_info_panel_button.setCheckable(True)
        self.toggle_info_panel_button.setChecked(True)
        _configure_action_a11y(
            self.toggle_info_panel_button,
            "Toggle Panel Informasi",
            "Panel Informasi — Tampilkan atau sembunyikan panel kanan untuk memperluas viewer. [F8]",
        )
        self.toggle_info_panel_button.clicked.connect(self.toggle_info_panel)

        layout.addWidget(self.save_result_action_button)
        layout.addWidget(self.snapshot_button)
        layout.addWidget(_make_tb_sep())
        layout.addWidget(self.toggle_info_panel_button)

        return toolbar_frame

    def _setup_status_bar(self) -> None:
        """Menyiapkan indikator terstruktur di status bar bawah."""
        sb = self.statusBar()
        sb.setObjectName("statusBar")

        self.status_file_info = QLabel("Tidak ada berkas terbuka")
        self.status_file_info.setObjectName("infoKey")
        self.status_file_info.setStyleSheet("color: #94a3b8; padding-right: 12px;")

        self.status_res_info = QLabel("-")
        self.status_res_info.setObjectName("infoKey")
        self.status_res_info.setStyleSheet("color: #94a3b8; font-family: Consolas, monospace; padding-right: 12px;")

        self.status_view_info = QLabel("Mode: Normal")
        self.status_view_info.setObjectName("infoKey")
        self.status_view_info.setStyleSheet("color: #94a3b8; padding-right: 12px;")

        self.status_zoom_info = QLabel("Zoom: -")
        self.status_zoom_info.setObjectName("infoKey")
        self.status_zoom_info.setStyleSheet("color: #38bdf8; font-family: Consolas, monospace; font-weight: bold; padding-right: 12px;")

        self.status_pixel_info = QLabel("")
        self.status_pixel_info.setObjectName("infoKey")
        self.status_pixel_info.setStyleSheet("color: #e2e8f0; font-family: Consolas, monospace; padding-right: 6px;")
        self.status_pixel_info.setVisible(False)

        sb.addPermanentWidget(self.status_file_info)
        sb.addPermanentWidget(self.status_res_info)
        sb.addPermanentWidget(self.status_view_info)
        sb.addPermanentWidget(self.status_zoom_info)
        sb.addPermanentWidget(self.status_pixel_info)

    # ------------------------------------------------------------------ REDESIGN HANDLERS & WINDOWS
    def _on_frame_list_activated(self, index: int) -> None:
        """Dipanggil saat pengguna mengklik atau menekan enter pada item di Frame List Panel (Panel B)."""
        if 0 <= index < self.sequence_manager.frame_count:
            self.select_sequence_frame(index)

    def _on_frame_selection_changed(self, selected_indices: list[int]) -> None:
        """Dipanggil saat status checkbox frame di Panel B berubah."""
        t0 = time.perf_counter()
        self._selected_frame_indices = list(selected_indices)
        total = self.sequence_manager.frame_count
        dt = time.perf_counter() - t0
        if total > 0:
            excluded_cnt = max(0, total - len(selected_indices))
            self.log_manager.verbose(
                LogModule.SEQUENCE,
                "User frame selection updated.",
                f"Selected: {len(selected_indices)}/{total} frames (Excluded by user: {excluded_cnt})",
                details={
                    "selected_frames": len(selected_indices),
                    "total_frames": total,
                    "excluded_by_user": excluded_cnt,
                    "duration_ms": round(dt * 1000.0, 2),
                },
            )

    def _get_current_active_scientific_data(self) -> np.ndarray | None:
        """Mendapatkan array float32/ilmiah dari frame aktif saat ini atau dari viewer."""
        if hasattr(self, "viewer") and self.viewer.has_image():
            sci = self.viewer.scientific_data()
            if sci is not None:
                return sci
        if self.sequence_manager.frame_count > 0:
            idx = self.sequence_manager.current_index
            if 0 <= idx < self.sequence_manager.frame_count:
                try:
                    loaded = self.sequence_manager.load_frame(idx)
                    return loaded.scientific_data
                except Exception as exc:
                    if hasattr(self, "log_manager"):
                        self.log_manager.warning(
                            LogModule.INPUT,
                            f"Failed to read scientific data for frame #{idx + 1}: {exc}",
                        )
        return None

    def open_histogram_window(self) -> None:
        """Membuka jendela analisis Histogram & Statistik Citra secara terpisah (standalone window)."""
        t0 = time.perf_counter()
        if self.histogram_window is None:
            from hilalone.gui.histogram_window import HistogramWindow

            self.histogram_window = HistogramWindow(parent=self)
        self.histogram_window.set_night_vision(self._is_night_vision)
        data = self._get_current_active_scientific_data()
        title = self._current_file_name or "Citra Aktif"
        self.histogram_window.set_image_data(data, title)
        self.histogram_window.show()
        self.histogram_window.raise_()
        self.histogram_window.activateWindow()
        dt = time.perf_counter() - t0
        self.log_manager.timeline_tracker.record_user_action(
            "HISTOGRAM_WINDOW_OPENED",
            module="HISTOGRAM",
            details={"target": title},
        )
        self.log_manager.info(
            LogModule.HISTOGRAM,
            f"Histogram & Image Statistics opened for '{title}'.",
            details={"target": title, "duration_ms": round(dt * 1000.0, 2)},
        )

    def open_curves_window(self) -> None:
        """Membuka jendela Transformasi Kurva secara terpisah (standalone window)."""
        if not self.viewer.has_image():
            self._show_error("Buka citra terlebih dahulu untuk menggunakan Transformasi Kurva.")
            return
        t0 = time.perf_counter()
        if self.curves_window is None:
            from hilalone.gui.curves_window import CurvesWindow

            self.curves_window = CurvesWindow(parent=self)
            self.curves_window.preview_requested.connect(self._on_curves_live_preview)
            self.curves_window.apply_requested.connect(self._on_curves_apply)
            self.curves_window.reset_requested.connect(self._on_curves_reset)

        self.curves_window.set_night_vision(self._is_night_vision)
        qimg = self.viewer.source_qimage()
        data = self._get_current_active_scientific_data()
        self._curves_backup_qimage = qimg.copy() if qimg is not None else None
        self._curves_backup_scientific_data = data.copy() if data is not None else None

        title = self._current_file_name or "Citra Aktif"
        self.curves_window.set_source_data(data, qimg, title)
        self.curves_window.show()
        self.curves_window.raise_()
        self.curves_window.activateWindow()
        dt = time.perf_counter() - t0
        self.log_manager.timeline_tracker.record_user_action(
            "CURVE_WINDOW_OPENED",
            module="CURVE",
            details={"target": title},
        )
        self.log_manager.info(
            LogModule.CURVE,
            f"Curve Transformation window opened for '{title}'.",
            details={"target": title, "duration_ms": round(dt * 1000.0, 2)},
        )

    def _build_quantitative_snapshots(self) -> tuple[dict[Any, Any], Any, tuple[float, float, float, float] | None]:
        """Menyusun dictionary read-only snapshot citra dari layer yang tersedia tanpa mengubah master data."""
        from hilalone.quantitative.data_source import SourceLayerKind, build_source_snapshot

        info = self._current_info
        fname = self._current_file_name or (info.file_name if info is not None else "citra_aktif")
        src_path = str(info.file_path) if (info is not None and getattr(info, "file_path", None)) else None
        src_fmt = str(getattr(info, "format_name", "") or "UNKNOWN")
        bit_depth = getattr(info, "original_bit_depth", None)

        snaps: dict[SourceLayerKind, Any] = {}
        pr = self._last_pipeline_result
        if pr is not None:
            if getattr(pr, "linear_result", None) is not None:
                snaps[SourceLayerKind.LINEAR_SCIENTIFIC] = build_source_snapshot(
                    pr.linear_result,
                    source_layer=SourceLayerKind.LINEAR_SCIENTIFIC,
                    filename=fname,
                    source_path=src_path,
                    source_format=src_fmt,
                    bit_depth=bit_depth,
                    revision_id="PIPELINE_LINEAR",
                    revision_counter=self._ahd_pipeline_rev_counter,
                    image_info=info,
                    is_calibrated_flat=getattr(pr, "calibrated_data", None) is not None,
                )
            if getattr(pr, "calibrated_data", None) is not None:
                snaps[SourceLayerKind.CALIBRATED_SCIENTIFIC] = build_source_snapshot(
                    pr.calibrated_data,
                    source_layer=SourceLayerKind.CALIBRATED_SCIENTIFIC,
                    filename=fname,
                    source_path=src_path,
                    source_format=src_fmt,
                    bit_depth=bit_depth,
                    revision_id="PIPELINE_CALIBRATED",
                    revision_counter=self._ahd_pipeline_rev_counter,
                    image_info=info,
                    is_calibrated_flat=True,
                )
            if getattr(pr, "stacked_data", None) is not None:
                snaps[SourceLayerKind.STACKED_SCIENTIFIC] = build_source_snapshot(
                    pr.stacked_data,
                    source_layer=SourceLayerKind.STACKED_SCIENTIFIC,
                    filename=fname,
                    source_path=src_path,
                    source_format=src_fmt,
                    bit_depth=bit_depth,
                    revision_id="PIPELINE_STACKED",
                    revision_counter=self._ahd_pipeline_rev_counter,
                    image_info=info,
                )
            if getattr(pr, "enhanced_result", None) is not None:
                snaps[SourceLayerKind.ENHANCED_PROCESSED] = build_source_snapshot(
                    pr.enhanced_result,
                    source_layer=SourceLayerKind.ENHANCED_PROCESSED,
                    filename=fname,
                    source_path=src_path,
                    source_format=src_fmt,
                    bit_depth=bit_depth,
                    revision_id="PIPELINE_ENHANCED",
                    revision_counter=self._ahd_pipeline_rev_counter,
                    image_info=info,
                )
            if getattr(pr, "display_result", None) is not None:
                snaps[SourceLayerKind.FINAL_DISPLAY] = build_source_snapshot(
                    pr.display_result,
                    source_layer=SourceLayerKind.FINAL_DISPLAY,
                    filename=fname,
                    source_path=src_path,
                    source_format=src_fmt,
                    bit_depth=8,
                    revision_id="FINAL_DISPLAY",
                    revision_counter=self._ahd_pipeline_rev_counter,
                    image_info=info,
                )

        if self._last_stacking_result is not None and getattr(self._last_stacking_result, "data", None) is not None:
            if SourceLayerKind.STACKED_SCIENTIFIC not in snaps:
                snaps[SourceLayerKind.STACKED_SCIENTIFIC] = build_source_snapshot(
                    self._last_stacking_result.data,
                    source_layer=SourceLayerKind.STACKED_SCIENTIFIC,
                    filename=fname,
                    source_path=src_path,
                    source_format=src_fmt,
                    bit_depth=bit_depth,
                    revision_id="STACKED",
                    revision_counter=self._ahd_stacking_rev_counter,
                    image_info=info,
                )

        orig_data = self._get_current_active_scientific_data()
        if orig_data is not None:
            snaps[SourceLayerKind.ORIGINAL_SCIENTIFIC] = build_source_snapshot(
                orig_data,
                source_layer=SourceLayerKind.ORIGINAL_SCIENTIFIC,
                filename=fname,
                source_path=src_path,
                source_format=src_fmt,
                bit_depth=bit_depth,
                revision_id="ORIGINAL",
                revision_counter=0,
                image_info=info,
            )

        preferred = (
            SourceLayerKind.LINEAR_SCIENTIFIC
            if SourceLayerKind.LINEAR_SCIENTIFIC in snaps
            else (
                SourceLayerKind.STACKED_SCIENTIFIC
                if SourceLayerKind.STACKED_SCIENTIFIC in snaps
                else SourceLayerKind.ORIGINAL_SCIENTIFIC
            )
        )

        # Ambil bounding box AHD terkuat bila tersedia (HANYA sebagai seed working ROI)
        ahd_bbox: tuple[float, float, float, float] | None = None
        dets = getattr(self.viewer, "_ahd_boxes", None) or ()
        if dets:
            top_det = max(dets, key=lambda d: float(getattr(d, "confidence", 0.0)))
            ahd_bbox = (
                float(getattr(top_det, "x1", 0.0)),
                float(getattr(top_det, "y1", 0.0)),
                float(getattr(top_det, "x2", 0.0)),
                float(getattr(top_det, "y2", 0.0)),
            )

        return snaps, preferred, ahd_bbox

    def open_quantitative_analysis_window(self) -> None:
        """Membuka workspace terpadu Quantitative Hilal Analysis (Phase 1 + Phase 2 + Phase 3)."""
        if not self.viewer.has_image():
            self._show_error("Buka citra terlebih dahulu untuk menggunakan Quantitative Hilal Analysis.")
            return
        t0 = time.perf_counter()
        if self.quantitative_window is None:
            from hilalone.gui.quantitative import QuantitativeAnalysisWindow

            self.quantitative_window = QuantitativeAnalysisWindow(
                parent=self,
                night_vision=self._is_night_vision,
            )
        snaps, preferred, ahd_bbox = self._build_quantitative_snapshots()
        if not snaps:
            self._show_error("Data citra tidak tersedia untuk analisis kuantitatif.")
            return

        self.quantitative_window.set_night_vision(self._is_night_vision)
        self.quantitative_window.set_source_snapshots(
            snaps,
            preferred_layer=preferred,
            ahd_bbox=ahd_bbox,
        )
        self.quantitative_window.show()
        self.quantitative_window.raise_()
        self.quantitative_window.activateWindow()
        dt = time.perf_counter() - t0
        title = self._current_file_name or "Citra Aktif"
        self.log_manager.info(
            LogModule.MEASUREMENT,
            f"Quantitative Hilal Analysis workspace opened for '{title}' ({len(snaps)} layer tersedia).",
            details={"target": title, "layers": len(snaps), "duration_ms": round(dt * 1000.0, 2)},
        )

    def _on_curves_live_preview(self, lut: np.ndarray, mode: str) -> None:
        """Menerapkan kurva secara instan ke layar untuk pratinjau."""
        from hilalone.gui.curves_window import apply_curve_lut_to_pixmap

        base_qimg = self._curves_backup_qimage if self._curves_backup_qimage is not None else self.viewer.source_qimage()
        if base_qimg is None:
            return
        pix = QPixmap.fromImage(base_qimg)
        curved_pix = apply_curve_lut_to_pixmap(pix, lut, mode)
        self.viewer.set_image(curved_pix.toImage(), self.viewer.scientific_data())

    def _on_curves_apply(self, lut: np.ndarray, mode: str) -> None:
        """Menerapkan kurva secara permanen ke tampilan dan data ilmiah."""
        t0 = time.perf_counter()
        if not self.viewer.has_image():
            return

        ctrl_points: list[tuple[float, float]] = (
            list(self.curves_window.canvas.points)
            if (self.curves_window is not None and hasattr(self.curves_window, "canvas"))
            else [(0.0, 0.0), (1.0, 1.0)]
        )

        from hilalone.gui.curves_window import apply_curve_lut_to_array, apply_curve_lut_to_pixmap

        base_qimg = self._curves_backup_qimage if self._curves_backup_qimage is not None else self.viewer.source_qimage()
        if base_qimg is not None:
            pix = QPixmap.fromImage(base_qimg)
            curved_pix = apply_curve_lut_to_pixmap(pix, lut, mode)
            curved_qimg = curved_pix.toImage()
        else:
            curved_qimg = None

        if self._curves_backup_scientific_data is not None:
            base_data = self._curves_backup_scientific_data
        else:
            base_data = self._get_current_active_scientific_data()

        curved_data = None
        if base_data is not None:
            curved_data = apply_curve_lut_to_array(base_data, lut, mode)

        if curved_qimg is not None:
            self.viewer.set_image(curved_qimg, curved_data)
            self._curves_backup_qimage = curved_qimg.copy()
            self._curves_backup_scientific_data = curved_data.copy() if curved_data is not None else None
            self._active_original_qimage = curved_qimg.copy()
            if hasattr(self, "_on_the_fly_previews"):
                self._on_the_fly_previews.clear()
            if hasattr(self, "_on_the_fly_preview_arrays"):
                self._on_the_fly_preview_arrays.clear()

        if self.curves_window is not None and self.curves_window.isVisible():
            self.curves_window.mark_applied()
            self.curves_window._source_data = curved_data
            self.curves_window._source_qimage = curved_qimg
            self.curves_window.canvas.set_histogram_data(curved_data)
            self.curves_window.canvas.set_points([(0.0, 0.0), (1.0, 1.0)])

        if self.histogram_window is not None and self.histogram_window.isVisible():
            self.histogram_window.set_image_data(curved_data, self._current_file_name or "Citra (Kurva)")

        self._curve_applied_in_session = True
        self._ahd_curves_rev_counter += 1
        self._ahd_curves_active = True
        self._sync_ahd_for_current_view()
        self.statusBar().showMessage("Transformasi Kurva berhasil diterapkan pada citra.", 3000)
        dt_curv = time.perf_counter() - t0
        self.log_manager.timeline_tracker.record_curve_processing_details(
            channel=mode,
            control_points=ctrl_points,
            duration_ms=dt_curv * 1000.0,
        )
        if self.log_manager.is_verbose_enabled:
            self.log_manager.verbose(
                LogModule.CURVE,
                f"Curve adjustment applied | Channel: {mode} | Control points: {len(ctrl_points)}.",
                details={
                    "operation": "PCHIP Spline Curve",
                    "channel": mode,
                    "control_points_count": len(ctrl_points),
                    "input_branch": "DISPLAY / Active View",
                    "output_branch": "DISPLAY / Active View",
                },
            )
        if self.log_manager.is_debug_enabled:
            self.log_manager.debug(
                LogModule.CURVE,
                f"PCHIP LUT generated: samples=256, dtype=float32, control_points={[(round(x, 4), round(y, 4)) for x, y in ctrl_points]}.",
                details={
                    "control_points": [(round(x, 4), round(y, 4)) for x, y in ctrl_points],
                    "lut_samples": 256,
                },
            )
        self.log_manager.success(
            LogModule.CURVE,
            "Curve transformation completed.",
            f"Mode: {mode} | Control points: {len(ctrl_points)} | {format_duration(duration_s=dt_curv)}",
            details={
                "channel": mode,
                "control_points_count": len(ctrl_points),
                "duration_ms": round(dt_curv * 1000.0, 3),
            },
        )

    def _on_curves_reset(self) -> None:
        """Mengembalikan tampilan citra ke kondisi sebelum kurva diubah."""
        if self._curves_backup_qimage is not None:
            self.viewer.set_image(self._curves_backup_qimage, self._curves_backup_scientific_data)
            self._ahd_curves_active = False
            self._sync_ahd_for_current_view()
            self.statusBar().showMessage("Kurva direset ke tampilan awal.", 2500)
            self.log_manager.info(LogModule.CURVE, "Curve adjustment reset to initial state.")

    def open_image_information_dialog(self) -> None:
        """Membuka jendela Image Information & Metadata Editor ala Siril FITS Header Editor."""
        t0 = time.perf_counter()
        if self.info_dialog is None:
            from hilalone.gui.info_dialog import ImageInformationDialog

            self.info_dialog = ImageInformationDialog(parent=self)
            self.info_dialog.metadata_edited.connect(self._on_metadata_edited)
        self.info_dialog.set_night_vision(self._is_night_vision)

        cards: list[tuple[str, str, str]] = []
        info: ImageInfo | None = self._current_info
        entry: SequenceFrameEntry | None = None

        if self.sequence_manager.frame_count > 0:
            idx = self.sequence_manager.current_index
            if 0 <= idx < self.sequence_manager.frame_count:
                entry = self.sequence_manager.entries[idx]
                if info is None and entry.info is not None:
                    info = entry.info

        file_name = (
            info.file_name
            if info is not None
            else (entry.file_name if entry is not None else (self._current_file_name or "Tidak ada berkas aktif"))
        )

        try:
            if entry is not None or info is not None:
                src_path = str(entry.source_path) if entry is not None else (str(info.path) if info is not None else "-")
                cards.append(("FILENAME", file_name, "Nama berkas citra"))
                cards.append(("FILE_PATH", src_path, "Jalur berkas di penyimpanan"))

                fmt_str = (
                    info.file_format
                    if info is not None
                    else (entry.file_format if entry is not None else "UNKNOWN")
                )
                cards.append(("FILE_FORMAT", str(fmt_str), "Format container citra"))

                if info is not None:
                    cards.append(("NAXIS1", str(info.width), "Lebar citra (piksel)"))
                    cards.append(("NAXIS2", str(info.height), "Tinggi citra (piksel)"))
                    cards.append(("CHANNELS", str(info.channels or 1), "Jumlah kanal sensor"))
                    cards.append(("BITPIX", str(info.original_bit_depth or 16), "Kedalaman bit data asli"))
                    if info.dtype_str:
                        cards.append(("DATATYPE", str(info.dtype_str), "Tipe data penyimpanan internal"))
                    if info.exif_orientation:
                        cards.append(("ORIENT", str(info.exif_orientation), "Orientasi EXIF/sensor"))

                    if info.fits_header is not None:
                        try:
                            _kw_map, raw_cards = _read_fits_header_cards_readonly(info.path, getattr(info, "hdu_index", 0) or 0)
                            existing_keys = {c[0].upper() for c in cards}
                            for k, v, cmt in raw_cards:
                                k_up = str(k).strip().upper()
                                if k_up and k_up not in existing_keys:
                                    v_clean = str(v).strip()
                                    if k_up in ("EXPTIME", "EXPOSURE") and v_clean:
                                        try:
                                            sec_val = float(v_clean)
                                            if math.isfinite(sec_val) and sec_val >= 0.0:
                                                v_clean = f"{sec_val:.2f} s"
                                        except (ValueError, TypeError):
                                            pass
                                    cards.append((str(k).strip(), v_clean, str(cmt).strip()))
                                    existing_keys.add(k_up)
                        except Exception as fits_err:
                            self.log_manager.warning("FITS", "Gagal membaca header FITS lengkap", str(fits_err))

                    if info.raw_metadata is not None:
                        meta = info.raw_metadata
                        cam_name = (
                            meta.format_camera_name()
                            if hasattr(meta, "format_camera_name")
                            else f"{meta.camera_make or ''} {meta.camera_model or ''}".strip()
                        )
                        raw_exptime_str = ""
                        if hasattr(meta, "shutter_speed_sec") and meta.shutter_speed_sec is not None:
                            try:
                                s_val = float(meta.shutter_speed_sec)
                                raw_exptime_str = f"{s_val:.2f} s" if (math.isfinite(s_val) and s_val >= 0.0) else f"{meta.shutter_speed_sec} s"
                            except (ValueError, TypeError):
                                raw_exptime_str = f"{meta.shutter_speed_sec} s"

                        raw_items = [
                            ("INSTRUME", cam_name, "Kamera / Instrumen"),
                            ("ISOSPEED", str(meta.iso_speed or "") if hasattr(meta, "iso_speed") else "", "Sensitivitas ISO sensor"),
                            ("EXPTIME", raw_exptime_str, "Waktu eksposur (shutter)"),
                            ("APERTUR", f"f/{meta.aperture_fnumber:.1f}" if (hasattr(meta, "aperture_fnumber") and meta.aperture_fnumber is not None) else "", "Bukaan lensa (aperture)"),
                            ("FOCALLEN", f"{meta.focal_length_mm:.1f} mm" if (hasattr(meta, "focal_length_mm") and meta.focal_length_mm is not None) else "", "Panjang fokus lensa"),
                            ("DATE-OBS", str(meta.timestamp_str or ""), "Waktu perekaman citra"),
                            ("BAYERPAT", str(getattr(meta, "cfa_pattern_str", "") or ""), "Pola Bayer CFA sensor"),
                        ]
                        existing_keys = {c[0].upper() for c in cards}
                        for k, v, cmt in raw_items:
                            if v and k.upper() not in existing_keys:
                                cards.append((k, v, cmt))
                                existing_keys.add(k.upper())

                    if info.video_metadata is not None:
                        v = info.video_metadata
                        v_items = [
                            ("CONTAINER", str(v.container_format), "Format kontainer video"),
                            ("CODEC", str(v.codec_name), "Codec kompresi video"),
                            ("FRAMECNT", str(v.frame_count), "Total frame dalam berkas video"),
                            ("FPS", f"{v.average_rate_fps:.2f}" if v.average_rate_fps else "-", "Frame rate rata-rata"),
                            ("PIX_FMT", str(v.pix_fmt or "-"), "Format piksel video asli"),
                            ("DURATION", f"{v.duration_sec:.2f} s" if v.duration_sec else "-", "Durasi total video"),
                        ]
                        existing_keys = {c[0].upper() for c in cards}
                        for k, v, cmt in v_items:
                            if v and k.upper() not in existing_keys:
                                cards.append((k, v, cmt))
                                existing_keys.add(k.upper())

                    if info.ser_metadata is not None:
                        s = info.ser_metadata
                        s_items = [
                            ("COLOR_ID", str(s.color_id), "ID Tata Warna SER"),
                            ("FRAMECNT", str(s.frame_count), "Jumlah frame SER"),
                            ("OBSERVER", str(s.observer or "-"), "Pengamat / Observer"),
                            ("TELESCOP", str(s.telescope or s.instrument or "-"), "Instrumen / Teleskop"),
                            ("DATE-OBS", str(getattr(s, "date_time_utc_str", None) or getattr(s, "date_time_local_str", None) or "-"), "Waktu perekaman"),
                        ]
                        existing_keys = {c[0].upper() for c in cards}
                        for k, v, cmt in s_items:
                            if v and k.upper() not in existing_keys:
                                cards.append((k, v, cmt))
                                existing_keys.add(k.upper())
            else:
                cards.append(("STATUS", "Tidak ada berkas aktif", "Buka citra untuk memeriksa metadata"))
        except Exception as exc:
            self.log_manager.warning("METADATA", "Galat ekstraksi metadata", str(exc))
            if not cards:
                cards.append(("FILENAME", file_name, "Nama berkas citra"))
                cards.append(("ERROR", str(exc), "Catatan pembacaan metadata"))

        # Sertakan metadata custom yang telah diedit/ditambahkan oleh pengguna
        for kw, (val, cmt) in self._custom_metadata.items():
            cards.append((kw, val, cmt))

        self.info_dialog.populate_metadata(cards, file_name)
        self.info_dialog.show()
        self.info_dialog.raise_()
        self.info_dialog.activateWindow()
        dt = time.perf_counter() - t0
        self.log_manager.timeline_tracker.record_user_action(
            "INFORMATION_WINDOW_OPENED",
            module="INPUT",
            details={"filename": file_name, "card_count": len(cards)},
        )
        self.log_manager.info(
            LogModule.INPUT,
            f"Image Information & Metadata Editor opened for '{file_name}'.",
            details={"filename": file_name, "card_count": len(cards), "duration_ms": round(dt * 1000.0, 2)},
        )

    def _on_metadata_edited(self, key: str, value: str, comment: str) -> None:
        """Handler saat pengguna memodifikasi atau menambah kartu metadata di info dialog."""
        t0 = time.perf_counter()
        self._custom_metadata[key] = (value, comment)
        dt = time.perf_counter() - t0
        self.log_manager.info(
            LogModule.INPUT,
            f"Metadata card updated: {key} = '{value}'.",
            details={"keyword": key, "value": value, "comment": comment, "duration_ms": round(dt * 1000.0, 2)},
        )

    def show_flat_info_dialog(self) -> None:
        """Menampilkan dialog informasi dan pedoman ilmiah kalibrasi Flat-Field HILALONE."""
        from hilalone.processing.stacking.flat_calibration import NORMALIZATION_FORMULA_TEXT

        msg_text = (
            "PEDOMAN KALIBRASI FLAT-FIELD (MVP 1.0)\n\n"
            "1. Tujuan Ilmiah:\n"
            "   Mengoreksi efek vignetting optik (penurunan cahaya ke tepi sensor/lensa) dan\n"
            "   variasi respons sensitivitas piksel secara non-destruktif sebelum ekstraksi\n"
            "   background dan stacking.\n\n"
            "2. Rumus Normalisasi Master Flat:\n"
            f"   {NORMALIZATION_FORMULA_TEXT}\n"
            "   (Normalisasi dilakukan dengan membagi master flat terhadap median dari seluruh\n"
            "    piksel yang valid: F > 0 dan berhingga)\n\n"
            "3. Persyaratan Berkas Flat:\n"
            "   • Pencahayaan Homogen : Flat frame harus berupa citra pencahayaan merata\n"
            "                          (twilight sky flat atau lightbox panel).\n"
            "   • Validitas Piksel    : Dilarang menggunakan flat gelap total\n"
            "                          (nilai piksel <= 0 atau bernilai NaN/Infinite).\n"
            "   • Format Fleksibel    : Mendukung Single Image, Multiple Files, Folder,\n"
            "                          Video (AVI/MP4/MOV), atau berkas astronomi SER.\n\n"
            "4. Multi-frame Light vs Flat:\n"
            "   Jumlah frame Light dan Flat tidak wajib sama. Seluruh frame Flat diagregasikan\n"
            "   menjadi SATU Master Flat berkualitas tinggi yang otomatis diaplikasikan ke seluruh\n"
            "   frame Light saat pemrosesan otomatis dijalankan."
        )
        QMessageBox.information(
            self,
            "Informasi Kalibrasi Flat-Field HILALONE",
            msg_text,
        )

    def toggle_night_vision_theme(self, active: bool | None = None, *, persist: bool = True) -> None:
        """Mengganti tema antarmuka antara Standard Dark dan Night Vision Red Theme."""
        t0 = time.perf_counter()
        if active is None:
            self._is_night_vision = not self._is_night_vision
        else:
            self._is_night_vision = bool(active)

        self.act_night_vision.blockSignals(True)
        self.act_night_vision.setChecked(self._is_night_vision)
        self.act_night_vision.blockSignals(False)

        self.btn_quick_night_vision.blockSignals(True)
        self.btn_quick_night_vision.setChecked(self._is_night_vision)
        self.btn_quick_night_vision.blockSignals(False)

        theme_mode = ThemeMode.NIGHT_VISION_RED if self._is_night_vision else ThemeMode.STANDARD_DARK
        stylesheet = get_theme_stylesheet(theme_mode)
        app = QApplication.instance()
        # Matikan repaint bertahap sementara agar pergantian tema terjadi dalam 1 kali composite instan
        self.setUpdatesEnabled(False)
        try:
            if app is not None:
                app.setStyleSheet(stylesheet)
            self._sync_windows_titlebar_theme(self._is_night_vision)
            self._apply_theme_to_widgets(self._is_night_vision)
        finally:
            self.setUpdatesEnabled(True)
            self.update()

        if persist:
            QTimer.singleShot(0, self._save_user_preferences)

        theme_name = "Night Vision Red" if self._is_night_vision else "Standard Dark"
        dt_theme = time.perf_counter() - t0
        self.log_manager.verbose(
            LogModule.DISPLAY,
            f"Tema antarmuka diubah ke {theme_name}.",
            details={"theme": theme_name, "duration_ms": round(dt_theme * 1000.0, 2)},
        )
        self.statusBar().showMessage(f"Tema antarmuka: {theme_name}", 3000)

    def _sync_windows_titlebar_theme(self, is_night_vision: bool) -> None:
        """Menyelaraskan warna title bar native Windows (DWM) dengan warna tema HILALONE."""
        if os.name != "nt":
            return
        try:
            import ctypes

            hwnd = int(self.winId())
            dwmapi = ctypes.windll.dwmapi
            dark_val = ctypes.c_int(1)
            dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark_val), ctypes.sizeof(dark_val))
            # Format COLORREF Win32: 0x00BBGGRR
            caption_col = ctypes.c_uint32(0x0004040D if is_night_vision else 0x00140C08)  # #0D0404 / #080C14
            border_col = ctypes.c_uint32(0x0014143D if is_night_vision else 0x0038251A)   # #3D1414 / #1A2538
            text_col = ctypes.c_uint32(0x00A5A5FC if is_night_vision else 0x00E1D5CB)     # #FCA5A5 / #CBD5E1
            dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption_col), ctypes.sizeof(caption_col))
            dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border_col), ctypes.sizeof(border_col))
            dwmapi.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(text_col), ctypes.sizeof(text_col))

            # Ganti Win32 class background brush (GCLP_HBRBACKGROUND = -10) dari putih bawaan ke warna tema gelap
            # agar WM_ERASEBKGND tidak pernah menampilkan area klien putih sebelum/selama Qt menggambar
            gdi32 = ctypes.windll.gdi32
            user32 = ctypes.windll.user32
            gdi32.CreateSolidBrush.argtypes = [ctypes.c_uint32]
            gdi32.CreateSolidBrush.restype = ctypes.c_void_p
            gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
            gdi32.DeleteObject.restype = ctypes.c_int
            set_class_long = getattr(user32, "SetClassLongPtrW", user32.SetClassLongW)
            set_class_long.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
            set_class_long.restype = ctypes.c_void_p

            new_brush = gdi32.CreateSolidBrush(caption_col.value)
            if new_brush:
                set_class_long(ctypes.c_void_p(hwnd), -10, ctypes.c_void_p(new_brush))
                if self._win32_bg_brush:
                    gdi32.DeleteObject(ctypes.c_void_p(self._win32_bg_brush))
                self._win32_bg_brush = int(new_brush)
        except Exception:
            pass

    def _set_windows_dwm_cloak(self, cloaked: bool) -> None:
        """Menyembunyikan/menampilkan komposisi DWM secara atomik (DWMWA_CLOAK=13) agar titlebar & isi UI tampil serentak."""
        if os.name != "nt":
            return
        if cloaked == self._is_dwm_cloaked:
            return
        try:
            import ctypes

            hwnd = int(self.winId())
            val = ctypes.c_int(1 if cloaked else 0)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 13, ctypes.byref(val), ctypes.sizeof(val))
            self._is_dwm_cloaked = bool(cloaked)
        except Exception:
            self._is_dwm_cloaked = False

    def _apply_theme_to_widgets(self, is_night_vision: bool, *, initial_startup: bool = False) -> None:
        """Menyelaraskan seluruh elemen visual, ikon, status bar, accordion, dan logo dengan tema aktif."""
        if initial_startup and not is_night_vision:
            # Saat startup mode Standard Dark, seluruh ikon, logo, dan accordion sudah dibuat dalam tema gelap di _build_ui().
            # Cukup terapkan style dinamis untuk splitter, preview_layer_button, dan toolbar atas agar startup jauh lebih cepat.
            tokens = get_theme_tokens(False)
            if hasattr(self, "main_splitter") and self.main_splitter is not None:
                self.main_splitter.setStyleSheet(f"QSplitter::handle {{ background-color: {tokens.border_subtle}; }}")
            if hasattr(self, "preview_layer_button") and self.preview_layer_button is not None:
                self.preview_layer_button.setStyleSheet(
                    f"""
                    QToolButton#previewLayerButton {{
                        background-color: {tokens.bg_panel};
                        color: {tokens.text_primary};
                        border: 1px solid {tokens.border_subtle};
                        border-radius: 5px;
                        padding: 3px 8px 3px 8px;
                        font-size: 8.5pt;
                        font-weight: 600;
                    }}
                    QToolButton#previewLayerButton:hover {{
                        background-color: {tokens.bg_surface};
                        border-color: {tokens.accent};
                    }}
                    QToolButton#previewLayerButton::menu-indicator {{
                        image: none;
                        width: 0px;
                    }}
                    """
                )
            self._apply_top_toolbar_style(False)
            return

        # 0. Ikon Jendela
        window_icon = get_app_icon(night_vision=is_night_vision)
        if not window_icon.isNull():
            self.setWindowIcon(window_icon)

        # 1. Logo Header (ringkas 22px)
        if hasattr(self, "logo_label"):
            logo_pixmap = get_header_logo_pixmap(target_height=22, night_vision=is_night_vision)
            if not logo_pixmap.isNull():
                self.logo_label.setPixmap(logo_pixmap)

        # 2. Tombol Aksi Cepat di Header (HD 18px di dalam kotak 34x34)
        if hasattr(self, "btn_quick_night_vision"):
            self.btn_quick_night_vision.setIcon(
                create_themed_vector_icon("moon", night_vision=is_night_vision, size=18)
            )
        if hasattr(self, "btn_quick_ahd"):
            self.btn_quick_ahd.setIcon(
                create_themed_vector_icon("crosshair", night_vision=is_night_vision, size=18)
            )
            self._refresh_ahd_button_style()
        if hasattr(self, "btn_ahd_conf"):
            self.btn_ahd_conf.setIcon(
                create_themed_vector_icon("sliders", night_vision=is_night_vision, size=18)
            )
        if hasattr(self, "btn_quick_histogram"):
            self.btn_quick_histogram.setIcon(
                create_themed_vector_icon("bar-chart-2", night_vision=is_night_vision, size=18)
            )
        if hasattr(self, "btn_quick_curves"):
            self.btn_quick_curves.setIcon(
                create_themed_vector_icon("trending-up", night_vision=is_night_vision, size=18)
            )
        if hasattr(self, "btn_quick_info"):
            self.btn_quick_info.setIcon(
                create_themed_vector_icon("info", night_vision=is_night_vision, size=18)
            )
        if hasattr(self, "btn_quick_console"):
            self.btn_quick_console.setIcon(
                create_themed_vector_icon("terminal", night_vision=is_night_vision, size=18)
            )
        if hasattr(self, "btn_quick_quantitative"):
            self.btn_quick_quantitative.setIcon(
                create_themed_vector_icon("quantitative", night_vision=is_night_vision, size=18)
            )
        self._apply_top_toolbar_style(is_night_vision)

        # 3. Toolbar Aksi Gambar (bawah viewer)
        action_buttons = [
            ("magnifier_button", "scan-eye", 20, False),
            ("zoom_out_button", "zoom-out", 20, False),
            ("zoom_in_button", "zoom-in", 20, False),
            ("fit_image_button", "scan", 20, False),
            ("original_size_button", "maximize", 20, False),
            ("rotate_ccw_button", "rotate-ccw", 20, False),
            ("rotate_cw_button", "rotate-cw", 20, False),
            ("flip_horizontal_button", "flip-horizontal", 20, False),
            ("flip_vertical_button", "flip-vertical", 20, False),
            ("negative_view_button", "negative-view", 20, False),
            ("preview_layer_button", "layers", 16, False),
            ("save_result_action_button", "save", 20, False),
            ("snapshot_button", "camera", 20, False),
            ("toggle_info_panel_button", "panel-right", 20, False),
        ]
        for attr, icon_name, icon_size, is_info in action_buttons:
            btn = getattr(self, attr, None)
            if btn is not None:
                btn.setIcon(
                    create_themed_vector_icon(
                        icon_name,
                        night_vision=is_night_vision,
                        is_info=is_info,
                        size=icon_size,
                    )
                )

        # 4. Kontrol Pemrosesan & Navigasi
        if hasattr(self, "btn_flat_info"):
            self.btn_flat_info.setIcon(
                create_themed_vector_icon("info", night_vision=is_night_vision, is_info=True, size=14)
            )
        if hasattr(self, "start_auto_process_button"):
            self.start_auto_process_button.setIcon(
                create_themed_vector_icon("play", night_vision=is_night_vision, size=16)
            )
        if hasattr(self, "select_flat_button"):
            self.select_flat_button.setIcon(
                create_themed_vector_icon("folder-open", night_vision=is_night_vision, size=15)
            )
        if hasattr(self, "preview_flat_button"):
            self.preview_flat_button.setIcon(
                create_themed_vector_icon("eye", night_vision=is_night_vision, size=15)
            )
        if hasattr(self, "clear_flat_button"):
            self.clear_flat_button.setIcon(
                create_themed_vector_icon("trash-2", night_vision=is_night_vision, size=15)
            )
        if hasattr(self, "toggle_before_after_button"):
            self.toggle_before_after_button.setIcon(
                create_themed_vector_icon("eye", night_vision=is_night_vision, size=15)
            )
        if hasattr(self, "prev_frame_button"):
            self.prev_frame_button.setIcon(
                create_themed_vector_icon("chevron-left", night_vision=is_night_vision, size=14)
            )
        if hasattr(self, "next_frame_button"):
            self.next_frame_button.setIcon(
                create_themed_vector_icon("chevron-right", night_vision=is_night_vision, size=14)
            )
        if hasattr(self, "fits_full_header_toggle"):
            icon_name = "chevron-down" if self.fits_full_header_toggle.isChecked() else "chevron-right"
            self.fits_full_header_toggle.setIcon(
                create_themed_vector_icon(icon_name, night_vision=is_night_vision, size=14)
            )

        # 5. Status Bar
        if hasattr(self, "status_file_info"):
            file_col = "#b91c1c" if is_night_vision else "#94a3b8"
            self.status_file_info.setStyleSheet(f"color: {file_col}; padding-right: 12px;")
        if hasattr(self, "status_res_info"):
            res_col = "#b91c1c" if is_night_vision else "#94a3b8"
            self.status_res_info.setStyleSheet(f"color: {res_col}; padding-right: 12px;")
        if hasattr(self, "status_view_info"):
            view_col = "#b91c1c" if is_night_vision else "#94a3b8"
            self.status_view_info.setStyleSheet(f"color: {view_col}; padding-right: 12px;")
        if hasattr(self, "status_zoom_info"):
            zoom_col = "#ef4444" if is_night_vision else "#38bdf8"
            self.status_zoom_info.setStyleSheet(f"color: {zoom_col}; font-weight: bold; padding-right: 12px;")
        if hasattr(self, "status_pixel_info"):
            pix_col = "#fca5a5" if is_night_vision else "#e2e8f0"
            self.status_pixel_info.setStyleSheet(f"color: {pix_col}; font-family: monospace; padding-right: 6px;")

        # 6. Accordion Groups & Sections
        if hasattr(self, "main_accordion_group"):
            self.main_accordion_group.set_night_vision(is_night_vision)
        if hasattr(self, "nested_accordion_group"):
            self.nested_accordion_group.set_night_vision(is_night_vision)

        accordion_sections = [
            "section_input_sequence",
            "section_processing",
            "section_image_info",
            "section_sensor_info",
            "section_camera_metadata",
            "section_fits_info",
            "section_video_info",
            "section_ser_info",
            "acc_nested_adv_settings",
            "acc_nested_flat",
            "acc_nested_master_flat",
            "acc_nested_preview",
            "acc_nested_results",
            "acc_nested_histogram",
        ]
        for sec_name in accordion_sections:
            sec = getattr(self, sec_name, None)
            if sec is not None and hasattr(sec, "set_night_vision"):
                sec.set_night_vision(is_night_vision)

        # 7. Viewer
        if hasattr(self, "viewer") and hasattr(self.viewer, "set_night_vision"):
            self.viewer.set_night_vision(is_night_vision)

        # 8. Top Panels (Panel A, B, C)
        for panel_attr in ("panel_a", "panel_b", "panel_c"):
            p = getattr(self, panel_attr, None)
            if p is not None and hasattr(p, "set_night_vision"):
                p.set_night_vision(is_night_vision)

        # 9. Child Analysis Panels & Property Inspector (Global Night Vision Red Parity)
        tokens = get_theme_tokens(is_night_vision)
        if hasattr(self, "main_splitter") and self.main_splitter is not None:
            self.main_splitter.setStyleSheet(f"QSplitter::handle {{ background-color: {tokens.border_subtle}; }}")
        if hasattr(self, "preview_layer_button") and self.preview_layer_button is not None:
            self.preview_layer_button.setStyleSheet(
                f"""
                QToolButton#previewLayerButton {{
                    background-color: {tokens.bg_panel};
                    color: {tokens.text_primary};
                    border: 1px solid {tokens.border_subtle};
                    border-radius: 5px;
                    padding: 3px 8px 3px 8px;
                    font-size: 8.5pt;
                    font-weight: 600;
                }}
                QToolButton#previewLayerButton:hover {{
                    background-color: {tokens.bg_surface};
                    border-color: {tokens.accent};
                }}
                QToolButton#previewLayerButton::menu-indicator {{
                    image: none;
                    width: 0px;
                }}
                """
            )
        if hasattr(self, "analysis_dock") and self.analysis_dock is not None:
            self.analysis_dock.setStyleSheet(
                f"""
                QDockWidget {{
                    color: {tokens.accent};
                    font-weight: 700;
                    font-size: 8.5pt;
                }}
                QDockWidget::title {{
                    background-color: {tokens.bg_panel};
                    border-top: 1px solid {tokens.border_subtle};
                    border-bottom: 1px solid {tokens.border_subtle};
                    padding: 4px 8px;
                }}
                QTabWidget::pane {{
                    border: none;
                    background-color: {tokens.bg_canvas};
                }}
                QTabBar::tab {{
                    background-color: {tokens.bg_panel};
                    color: {tokens.text_secondary};
                    border: 1px solid {tokens.border_subtle};
                    border-bottom: none;
                    padding: 4px 12px;
                    font-size: 8.5pt;
                }}
                QTabBar::tab:selected {{
                    background-color: {tokens.bg_surface};
                    color: {tokens.accent};
                    font-weight: 700;
                }}
                """
            )
        if self.histogram_window is not None and hasattr(self.histogram_window, "set_night_vision"):
            self.histogram_window.set_night_vision(is_night_vision)
        if self.curves_window is not None and hasattr(self.curves_window, "set_night_vision"):
            self.curves_window.set_night_vision(is_night_vision)
        if self.info_dialog is not None and hasattr(self.info_dialog, "set_night_vision"):
            self.info_dialog.set_night_vision(is_night_vision)
        if getattr(self, "quantitative_window", None) is not None and hasattr(self.quantitative_window, "set_night_vision"):
            self.quantitative_window.set_night_vision(is_night_vision)

        # 9. Console Panel
        if hasattr(self, "console_panel") and hasattr(self.console_panel, "set_night_vision"):
            self.console_panel.set_night_vision(is_night_vision)

        # 10. Dialog Help & Pembaruan + Quantitative Analysis
        if getattr(self, "quantitative_window", None) is not None:
            self.quantitative_window.set_night_vision(is_night_vision)
        if getattr(self, "about_dialog", None) is not None:
            self.about_dialog.apply_theme(is_night_vision)
        if getattr(self, "quantitative_window", None) is not None:
            self.quantitative_window.close()
        if getattr(self, "update_dialog", None) is not None:
            self.update_dialog.apply_theme(is_night_vision)
        if getattr(self, "update_notification_dialog", None) is not None:
            self.update_notification_dialog.apply_theme(is_night_vision)

    def toggle_console_panel(self, visible: bool | None = None) -> None:
        """Menampilkan atau menyembunyikan panel Console / Processing Log di bagian bawah."""
        if visible is None:
            visible = not self.console_panel.isVisible()
        else:
            visible = bool(visible)

        self.console_panel.setVisible(visible)
        self.act_console_log.blockSignals(True)
        self.act_console_log.setChecked(visible)
        self.act_console_log.blockSignals(False)

        if hasattr(self, "act_toggle_console"):
            self.act_toggle_console.blockSignals(True)
            self.act_toggle_console.setChecked(visible)
            self.act_toggle_console.blockSignals(False)

        self.btn_quick_console.blockSignals(True)
        self.btn_quick_console.setChecked(visible)
        self.btn_quick_console.blockSignals(False)

    def toggle_info_panel(self, visible: bool | None = None) -> None:
        """Menampilkan atau menyembunyikan panel informasi & pemrosesan kanan agar viewer lebih luas [F8]."""
        if not hasattr(self, "info_panel_widget"):
            return
        if visible is None:
            visible = not self.info_panel_widget.isVisible()
        else:
            visible = bool(visible)
        self.info_panel_widget.setVisible(visible)
        if hasattr(self, "act_toggle_info_panel"):
            self.act_toggle_info_panel.blockSignals(True)
            self.act_toggle_info_panel.setChecked(visible)
            self.act_toggle_info_panel.blockSignals(False)
        if hasattr(self, "toggle_info_panel_button"):
            self.toggle_info_panel_button.blockSignals(True)
            self.toggle_info_panel_button.setChecked(visible)
            self.toggle_info_panel_button.blockSignals(False)

    def _on_viewer_zoom_changed(self, zoom_factor: float, is_fit_mode: bool) -> None:
        """Memperbarui persentase zoom pada status bar saat zoom gambar berubah."""
        pct = int(round(zoom_factor * 100))
        if is_fit_mode:
            self.status_zoom_info.setText(f"Zoom: Fit ({pct}%)")
        elif math.isclose(zoom_factor, 1.0, rel_tol=1e-3):
            self.status_zoom_info.setText("Zoom: 100% (1:1)")
        else:
            self.status_zoom_info.setText(f"Zoom: {pct}%")
        last_zoom = getattr(self, "_last_logged_zoom_pct", None)
        if hasattr(self, "viewer") and self.viewer.has_image() and last_zoom != (pct, bool(is_fit_mode)):
            self._last_logged_zoom_pct = (pct, bool(is_fit_mode))
            if self.log_manager.is_debug_enabled:
                self.log_manager.debug(
                    LogModule.VIEWER,
                    f"Zoom viewer diperbarui: {'Fit ' if is_fit_mode else ''}{pct}%",
                    details={"zoom_factor": round(float(zoom_factor), 4), "fit_mode": bool(is_fit_mode)},
                )

    def _on_viewer_pixel_hovered(self, img_x: int, img_y: int, val_str: str) -> None:
        """Memperbarui pembacaan koordinat piksel dan nilai intensitas di status bar."""
        if img_x >= 0 and img_y >= 0:
            self.status_pixel_info.setText(f"X:{img_x} Y:{img_y} | {val_str}")
        else:
            self.status_pixel_info.setText("")

    def _on_magnifier_toggled(self, checked: bool) -> None:
        """Menghidupkan atau mematikan Hover Magnifier."""
        self.viewer.set_magnifier_active(checked)
        if checked:
            self.statusBar().showMessage(
                f"Hover Magnifier aktif ({self.viewer.magnifier_zoom()}×). Arahkan mouse di atas gambar."
            )
        else:
            self.statusBar().showMessage("Hover Magnifier dinonaktifkan.")

    def _set_magnifier_zoom(self, zoom: int) -> None:
        """Mengatur faktor perbesaran Hover Magnifier (2x, 4x, atau 8x)."""
        self.viewer.set_magnifier_zoom(zoom)
        self.mag_2x_action.setChecked(zoom == 2)
        self.mag_4x_action.setChecked(zoom == 4)
        self.mag_8x_action.setChecked(zoom == 8)
        self.statusBar().showMessage(f"Perbesaran Hover Magnifier diatur ke {zoom}×.")

    def _on_negative_view_toggled(self, checked: bool) -> None:
        """Mengalihkan mode tampilan viewer antara Normal View dan Negative View."""
        if not self.viewer.has_image():
            if self.negative_view_button.isChecked():
                self.negative_view_button.blockSignals(True)
                self.negative_view_button.setChecked(False)
                self.negative_view_button.blockSignals(False)
            self.viewer.set_negative_view(False)
            return

        self.viewer.set_negative_view(checked)
        if checked:
            self.log_manager.verbose(
                LogModule.VIEWER,
                "Mode tampilan diubah ke Negative View (inversi pratinjau non-destruktif).",
            )
            self.statusBar().showMessage("Tampilan Negative View aktif (data ilmiah tidak berubah).", 2500)
        else:
            self.log_manager.verbose(
                LogModule.VIEWER,
                "Mode tampilan dikembalikan ke Normal View.",
            )
            self.statusBar().showMessage("Tampilan Normal View aktif.", 2500)

    def _refresh_image_toolbar_state(self) -> None:
        """Memperbarui status ketersediaan tombol toolbar aksi gambar."""
        has_img = self.viewer.has_image()
        self.magnifier_button.setEnabled(has_img)
        self.zoom_out_button.setEnabled(has_img)
        self.zoom_in_button.setEnabled(has_img)
        self.fit_image_button.setEnabled(has_img)
        self.original_size_button.setEnabled(has_img)
        self.rotate_ccw_button.setEnabled(has_img)
        self.rotate_cw_button.setEnabled(has_img)
        self.flip_horizontal_button.setEnabled(has_img)
        self.flip_vertical_button.setEnabled(has_img)
        self.negative_view_button.setEnabled(has_img)
        self.snapshot_button.setEnabled(has_img)

        has_save_data = (
            has_img
            or (self._last_stacking_result is not None)
            or (self._last_pipeline_result is not None)
        )
        self.save_result_action_button.setEnabled(has_save_data)

        # Pengaturan ketersediaan item menu simpan
        has_pipeline = self._last_pipeline_result is not None
        has_stacking = self._last_stacking_result is not None
        self.act_save_linear_fits.setEnabled(has_pipeline or has_stacking or has_img)
        self.act_save_linear_tiff.setEnabled(has_pipeline or has_stacking or has_img)
        self.act_save_enhanced_fits.setEnabled(has_pipeline)
        self.act_save_display_png.setEnabled(has_img or has_pipeline or has_stacking)

        if not has_img:
            self.magnifier_button.setChecked(False)
            self.viewer.set_magnifier_active(False)
            self.negative_view_button.blockSignals(True)
            self.negative_view_button.setChecked(False)
            self.negative_view_button.blockSignals(False)
            self.viewer.set_negative_view(False)

    # ------------------------------------------------- TRANSFORMASI CITRA (ROTASI & FLIP)
    def _apply_geometric_transform_to_all_layers(
        self,
        qimage_transform_fn: Any,
        array_transform_fn: Any,
    ) -> None:
        """Menerapkan transformasi geometris (rotasi/flip) secara sinkron ke seluruh layer pratinjau dan data ilmiah."""
        # 1. Update active original & original unprocessed
        if self._active_original_qimage is not None:
            self._active_original_qimage = qimage_transform_fn(self._active_original_qimage)
        if hasattr(self, "_original_unprocessed_qimage") and self._original_unprocessed_qimage is not None:
            self._original_unprocessed_qimage = qimage_transform_fn(self._original_unprocessed_qimage)

        # 2. Update curves backup & array aktif jika ada
        if self._curves_backup_qimage is not None:
            self._curves_backup_qimage = qimage_transform_fn(self._curves_backup_qimage)
        if self._curves_backup_scientific_data is not None:
            self._curves_backup_scientific_data = array_transform_fn(self._curves_backup_scientific_data)
        if self._active_raw_scientific_data is not None:
            self._active_raw_scientific_data = array_transform_fn(self._active_raw_scientific_data)
        if self._active_demosaiced_rgb is not None:
            self._active_demosaiced_rgb = array_transform_fn(self._active_demosaiced_rgb)
        if self._last_stacking_result is not None and self._last_stacking_result.stacked_scientific_data is not None:
            self._last_stacking_result = replace(
                self._last_stacking_result,
                stacked_scientific_data=array_transform_fn(self._last_stacking_result.stacked_scientific_data),
                preview=(
                    qimage_transform_fn(self._last_stacking_result.preview)
                    if self._last_stacking_result.preview is not None and not self._last_stacking_result.preview.isNull()
                    else self._last_stacking_result.preview
                ),
            )

        # 3. Update pipeline previews & scientific result jika ada (immutable replace pada PipelineResult)
        if self._last_pipeline_result is not None:
            pipe_res = self._last_pipeline_result
            new_previews = dict(pipe_res.previews) if getattr(pipe_res, "previews", None) else {}
            for k, prev_img in list(new_previews.items()):
                if prev_img is not None and not prev_img.isNull():
                    new_previews[k] = qimage_transform_fn(prev_img)
            self._last_pipeline_result = replace(
                pipe_res,
                previews=new_previews,
                original_data=array_transform_fn(pipe_res.original_data) if pipe_res.original_data is not None else None,
                calibrated_data=(
                    array_transform_fn(pipe_res.calibrated_data) if pipe_res.calibrated_data is not None else None
                ),
                stacked_data=array_transform_fn(pipe_res.stacked_data) if pipe_res.stacked_data is not None else None,
                background_model=(
                    array_transform_fn(pipe_res.background_model) if pipe_res.background_model is not None else None
                ),
                linear_result=array_transform_fn(pipe_res.linear_result) if pipe_res.linear_result is not None else None,
                enhanced_result=(
                    array_transform_fn(pipe_res.enhanced_result) if pipe_res.enhanced_result is not None else None
                ),
                display_result=(
                    array_transform_fn(pipe_res.display_result) if pipe_res.display_result is not None else None
                ),
            )

        # 4. Kosongkan cache on-the-fly previews agar dihitung ulang dari data terputar
        if hasattr(self, "_on_the_fly_previews"):
            self._on_the_fly_previews.clear()
        if hasattr(self, "_on_the_fly_preview_arrays"):
            self._on_the_fly_preview_arrays.clear()

        # 5. Sinkronisasi info resolusi dan dialog/window eksternal
        sz = self.viewer.raw_image_size()
        if hasattr(self, "status_res_info"):
            self.status_res_info.setText(f"{sz.width()} × {sz.height()} px")
        if self.histogram_window is not None and self.histogram_window.isVisible():
            self.histogram_window.set_image_data(self.viewer.scientific_data(), self._current_file_name)
        if self.curves_window is not None and self.curves_window.isVisible():
            self.curves_window.set_source_data(
                self.viewer.scientific_data(), self.viewer.source_qimage(), self._current_file_name
            )

    def rotate_image_cw(self) -> None:
        """Memutar citra aktif 90° searah jarum jam (Clockwise)."""
        if not self.viewer.has_image():
            return
        t0 = time.perf_counter()
        old_size = self.viewer.raw_image_size()
        self.viewer.rotate_cw()
        import numpy as np

        self._apply_geometric_transform_to_all_layers(
            lambda img: img.transformed(QTransform().rotate(90), Qt.TransformationMode.FastTransformation),
            lambda arr: np.ascontiguousarray(np.rot90(arr, k=-1, axes=(0, 1))),
        )
        self._on_viewer_geometry_transformed("cw", old_size.width(), old_size.height())
        dt = time.perf_counter() - t0
        self.log_manager.info(
            LogModule.VIEWER,
            "Image rotated 90° clockwise (CW).",
            format_duration(duration_s=dt),
            details={"duration_ms": round(dt * 1000.0, 3)},
        )
        self.statusBar().showMessage("Citra diputar 90° searah jarum jam (CW).", 2500)

    def rotate_image_ccw(self) -> None:
        """Memutar citra aktif 90° berlawanan arah jarum jam (Counter-Clockwise)."""
        if not self.viewer.has_image():
            return
        t0 = time.perf_counter()
        old_size = self.viewer.raw_image_size()
        self.viewer.rotate_ccw()
        import numpy as np

        self._apply_geometric_transform_to_all_layers(
            lambda img: img.transformed(QTransform().rotate(-90), Qt.TransformationMode.FastTransformation),
            lambda arr: np.ascontiguousarray(np.rot90(arr, k=1, axes=(0, 1))),
        )
        self._on_viewer_geometry_transformed("ccw", old_size.width(), old_size.height())
        dt = time.perf_counter() - t0
        self.log_manager.info(
            LogModule.VIEWER,
            "Image rotated 90° counter-clockwise (CCW).",
            format_duration(duration_s=dt),
            details={"duration_ms": round(dt * 1000.0, 3)},
        )
        self.statusBar().showMessage("Citra diputar 90° berlawanan arah jarum jam (CCW).", 2500)

    def flip_image_horizontal(self) -> None:
        """Membalik citra aktif secara horizontal (Mirror Kiri-Kanan)."""
        if not self.viewer.has_image():
            return
        t0 = time.perf_counter()
        old_size = self.viewer.raw_image_size()
        self.viewer.flip_horizontal()
        import numpy as np

        self._apply_geometric_transform_to_all_layers(
            lambda img: img.transformed(QTransform().scale(-1, 1)),
            lambda arr: np.ascontiguousarray(np.flip(arr, axis=1)),
        )
        self._on_viewer_geometry_transformed("flip_h", old_size.width(), old_size.height())
        dt = time.perf_counter() - t0
        self.log_manager.info(
            LogModule.VIEWER,
            "Image flipped horizontally.",
            format_duration(duration_s=dt),
            details={"duration_ms": round(dt * 1000.0, 3)},
        )
        self.statusBar().showMessage("Citra dibalik secara horizontal (Flip Horizontal).", 2500)

    def flip_image_vertical(self) -> None:
        """Membalik citra aktif secara vertikal (Mirror Atas-Bawah)."""
        if not self.viewer.has_image():
            return
        t0 = time.perf_counter()
        old_size = self.viewer.raw_image_size()
        self.viewer.flip_vertical()
        import numpy as np

        self._apply_geometric_transform_to_all_layers(
            lambda img: img.transformed(QTransform().scale(1, -1)),
            lambda arr: np.ascontiguousarray(np.flip(arr, axis=0)),
        )
        self._on_viewer_geometry_transformed("flip_v", old_size.width(), old_size.height())
        dt = time.perf_counter() - t0
        self.log_manager.info(
            LogModule.VIEWER,
            "Image flipped vertically.",
            format_duration(duration_s=dt),
            details={"duration_ms": round(dt * 1000.0, 3)},
        )
        self.statusBar().showMessage("Citra dibalik secara vertikal (Flip Vertical).", 2500)

    def open_active_source_folder(self) -> bool:
        """Membuka folder tempat berkas sumber aktif dan hasil penyimpanan berada di Windows Explorer."""
        src_dir = self.storage_manager.get_source_directory()
        if src_dir is None or not src_dir.exists():
            self._show_error("Belum ada folder sumber aktif yang dapat dibuka.")
            return False
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(src_dir)))
        return True

    def _sync_active_source_storage(self, sources: Path | list[Path] | None) -> None:
        """Menyelaraskan SourceDirectoryManager & menu akses folder saat sumber aktif berubah."""
        if sources is None:
            self.storage_manager.clear_active_source()
            if hasattr(self, "act_open_source_folder"):
                self.act_open_source_folder.setEnabled(False)
            return

        ctx = self.storage_manager.switch_active_source(sources)
        if ctx.needs_user_directory_choice and "PYTEST_CURRENT_TEST" not in os.environ:
            chosen = QFileDialog.getExistingDirectory(
                self,
                "Sumber berasal dari beberapa folder berbeda — Pilih Folder Output Bersama",
                str(Path(self._last_dir) if self._last_dir else Path.home()),
            )
            if chosen:
                self.storage_manager.set_manual_batch_directory(chosen)
        src_dir = self.storage_manager.get_source_directory()
        if hasattr(self, "act_open_source_folder"):
            self.act_open_source_folder.setEnabled(src_dir is not None and src_dir.exists())

    def take_quick_snapshot(self) -> Path | None:
        """Mengambil tangkapan layar bersih area gambar aktif (Quick Snapshot) format PNG ke folder sumber."""
        t0 = time.perf_counter()
        if not self.viewer.has_image():
            self._show_error("Tidak ada gambar yang sedang ditampilkan untuk diambil snapshot.")
            return None

        target_dir = self.storage_manager.get_default_output_directory(fallback=self._last_dir)
        ok, reason = self.storage_manager.validate_output_directory(target_dir)
        if not ok:
            if "PYTEST_CURRENT_TEST" in os.environ:
                self._show_error(f"Folder sumber tidak dapat ditulisi:\n{reason}")
                return None
            alt_dir = QFileDialog.getExistingDirectory(
                self,
                f"Folder sumber tidak dapat ditulisi ({reason}) — Pilih Folder Alternatif",
                str(Path.home()),
            )
            if not alt_dir:
                return None
            target_dir = Path(alt_dir)
            ok2, reason2 = self.storage_manager.validate_output_directory(target_dir)
            if not ok2:
                self._show_error(f"Folder alternatif tidak dapat ditulisi:\n{reason2}")
                return None

        candidate_path = self.storage_manager.get_export_path(
            "snapshot",
            "png",
            directory=target_dir,
            avoid_collision=True,
        )

        pixmap = self.viewer.render_view_pixmap()
        if pixmap.isNull():
            self.log_manager.error(
                LogModule.EXPORT,
                "Gagal merender tangkapan layar untuk Quick Snapshot.",
                operation="quick_snapshot",
            )
            self._show_error("Gagal merender tangkapan layar gambar.")
            return None

        from PySide6.QtCore import QBuffer, QIODevice
        from hilalone.core.storage import StorageError, atomic_write_bytes

        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        saved_mem = pixmap.save(buf, "PNG")
        raw_png = bytes(buf.data())
        buf.close()
        if not saved_mem or not raw_png:
            self._show_error("Gagal mengodekan tangkapan layar ke PNG.")
            return None

        try:
            ctx = self.storage_manager.get_active_context()
            candidate_path = atomic_write_bytes(
                candidate_path,
                raw_png,
                allow_overwrite=False,
                source_paths=ctx.source_paths,
            )
        except StorageError as err:
            self.log_manager.error(
                LogModule.EXPORT,
                f"Gagal menyimpan snapshot ke '{candidate_path.name}'.",
                str(err),
                operation="quick_snapshot",
                details={"target_path": str(candidate_path)},
            )
            self._show_error(str(err))
            return None

        dt_snap = time.perf_counter() - t0
        log_output_saved(
            self.log_manager,
            candidate_path,
            product_category="Quick Snapshot PNG",
            duration_ms=dt_snap * 1000.0,
        )
        self.statusBar().showMessage(f"Snapshot saved · {candidate_path}")
        self.stacking_status_label.setText(f"Snapshot cepat tersimpan: {candidate_path.name}")
        return candidate_path

    def _populate_key_value_grid(
        self,
        grid: QGridLayout,
        rows: tuple[tuple[str, str], ...],
        key_min_width: int = 112,
        target_keys: dict[str, QLabel] | None = None,
        target_values: dict[str, QLabel] | None = None,
    ) -> None:
        """Mengisi QGridLayout 2 kolom (label di kiri, nilai word-wrapped di kanan)."""
        keys_dict = self._info_keys if target_keys is None else target_keys
        vals_dict = self._info_values if target_values is None else target_values
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)
        grid.setColumnStretch(0, 0)
        grid.setColumnStretch(1, 1)

        for row_idx, (key, label_text) in enumerate(rows):
            key_label = QLabel(label_text)
            key_label.setObjectName("infoKey")
            key_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            key_label.setMinimumWidth(key_min_width)

            value_label = QLabel(EMPTY_VALUE)
            value_label.setObjectName("infoValue")
            value_label.setWordWrap(True)
            value_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            value_label.setSizePolicy(
                QSizePolicy.Policy.Ignored,
                QSizePolicy.Policy.Preferred,
            )
            value_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

            grid.addWidget(key_label, row_idx, 0, Qt.AlignmentFlag.AlignTop)
            grid.addWidget(value_label, row_idx, 1, Qt.AlignmentFlag.AlignTop)
            keys_dict[key] = key_label
            vals_dict[key] = value_label

    def _create_section_card(
        self,
        title_text: str,
        rows: tuple[tuple[str, str], ...],
    ) -> tuple[AccordionSection, QLabel]:
        """Membuat satu kartu kelompok informasi sebagai AccordionSection dengan header dan grid 2 kolom."""
        card = AccordionSection(title_text)
        grid = QGridLayout()
        grid.setContentsMargins(4, 4, 4, 4)
        grid.setSpacing(6)
        self._populate_key_value_grid(grid, rows)
        card.add_layout(grid)
        return card, card.title_label

    def _build_fits_info_card(self) -> AccordionSection:
        """Membangun kartu 'Informasi FITS' sebagai AccordionSection dengan 3 sub-kelompok + bagian collapsible 'Header FITS Lengkap'."""
        card = AccordionSection("Informasi FITS")
        self.header_fits_info = card.title_label
        layout = card.content_layout

        # Sub-kelompok A: Struktur Data
        self.fits_sub_struct_label = QLabel("A. Struktur Data")
        self.fits_sub_struct_label.setObjectName("subSectionHeader")
        layout.addWidget(self.fits_sub_struct_label)
        struct_grid = QGridLayout()
        self._populate_key_value_grid(struct_grid, _FITS_STRUCT_ROWS, key_min_width=106)
        layout.addLayout(struct_grid)

        # Sub-kelompok B: Informasi Observasi
        self.fits_sub_obs_label = QLabel("B. Informasi Observasi")
        self.fits_sub_obs_label.setObjectName("subSectionHeader")
        layout.addWidget(self.fits_sub_obs_label)
        obs_grid = QGridLayout()
        self._populate_key_value_grid(obs_grid, _FITS_OBS_ROWS, key_min_width=106)
        layout.addLayout(obs_grid)

        # Sub-kelompok C: Informasi Instrumen
        self.fits_sub_inst_label = QLabel("C. Informasi Instrumen")
        self.fits_sub_inst_label.setObjectName("subSectionHeader")
        layout.addWidget(self.fits_sub_inst_label)
        inst_grid = QGridLayout()
        self._populate_key_value_grid(inst_grid, _FITS_INST_ROWS, key_min_width=106)
        layout.addLayout(inst_grid)

        # Bagian Collapsible: Header FITS Lengkap
        self.fits_full_header_toggle = QPushButton("Header FITS Lengkap")
        self.fits_full_header_toggle.setObjectName("collapsibleButton")
        self.fits_full_header_toggle.setIcon(
            create_themed_vector_icon("chevron-right", night_vision=self._is_night_vision, size=14)
        )
        self.fits_full_header_toggle.setIconSize(QSize(14, 14))
        self.fits_full_header_toggle.setCheckable(True)
        self.fits_full_header_toggle.setChecked(False)
        self.fits_full_header_toggle.toggled.connect(self._on_fits_full_header_toggled)
        layout.addWidget(self.fits_full_header_toggle)

        self.fits_full_header_container = QFrame()
        self.fits_full_header_container.setObjectName("fullHeaderBox")
        full_box_layout = QVBoxLayout(self.fits_full_header_container)
        full_box_layout.setContentsMargins(8, 8, 8, 8)
        full_box_layout.setSpacing(4)

        self.fits_full_header_grid = QGridLayout()
        self.fits_full_header_grid.setHorizontalSpacing(10)
        self.fits_full_header_grid.setVerticalSpacing(4)
        self.fits_full_header_grid.setColumnStretch(0, 0)
        self.fits_full_header_grid.setColumnStretch(1, 1)
        full_box_layout.addLayout(self.fits_full_header_grid)

        # Label di memori yang menyimpan seluruh kartu header asli secara utuh untuk pengujian/inspeksi,
        # tidak dimasukkan ke dalam visual layout agar tidak menduplikasi tampilan tabel grid.
        self.fits_full_header_raw_label = QLabel(EMPTY_VALUE)
        self.fits_full_header_raw_label.setObjectName("infoValue")
        self.fits_full_header_raw_label.setVisible(False)
        self._info_values["fits_full_header"] = self.fits_full_header_raw_label

        self.fits_full_header_container.setVisible(False)
        layout.addWidget(self.fits_full_header_container)
        return card

    def _on_fits_full_header_toggled(self, checked: bool) -> None:
        icon_name = "chevron-down" if checked else "chevron-right"
        self.fits_full_header_toggle.setIcon(
            create_themed_vector_icon(icon_name, night_vision=self._is_night_vision, size=14)
        )
        count_suffix = f" ({self._full_fits_card_count})" if self._full_fits_card_count > 0 else ""
        self.fits_full_header_toggle.setText(f"Header FITS Lengkap{count_suffix}")
        self.fits_full_header_container.setVisible(checked)

    def _build_processing_card(self) -> AccordionSection:
        """Membangun kartu 'AUTOMATED PROCESSING' sebagai AccordionSection dengan kontrol utama dan nested accordions."""
        card = AccordionSection("AUTOMATED PROCESSING")
        card.setObjectName("accordionSection")
        self.header_processing = card.title_label
        layout = card.content_layout
        layout.setSpacing(8)

        # A. Profile selector (disembunyikan dari UI; aplikasi berjalan di mode Standar Basic tunggal)
        self.profile_combo = QComboBox()
        self.profile_combo.addItem(
            "Basic — Standar HILALONE (Cepat & Ilmiah)", ProcessingProfile.BASIC.value
        )
        self.profile_combo.setCurrentIndex(0)
        self.profile_combo.setEnabled(False)
        self.profile_combo.setVisible(False)
        self.profile_combo.currentIndexChanged.connect(self._on_profile_combo_changed)

        self.profile_summary_label = QLabel("")
        self.profile_summary_label.setObjectName("infoKey")
        self.profile_summary_label.setWordWrap(True)
        self.profile_summary_label.setVisible(False)

        # Flat Calibration (Opsional)
        flat_check_row = QHBoxLayout()
        flat_check_row.setSpacing(6)
        self.flat_checkbox = QCheckBox("Apply Flat Calibration (Opsional)")
        self.flat_checkbox.setChecked(False)
        self.flat_checkbox.toggled.connect(self._on_flat_checkbox_toggled)
        self.btn_flat_info = QToolButton()
        self.btn_flat_info.setObjectName("flatInfoButton")
        self.btn_flat_info.setIcon(
            create_themed_vector_icon("info", night_vision=self._is_night_vision, is_info=True, size=14)
        )
        self.btn_flat_info.setIconSize(QSize(14, 14))
        self.btn_flat_info.setToolTip("Informasi & Pedoman Ilmiah Kalibrasi Flat-Field HILALONE")
        self.btn_flat_info.setFixedSize(22, 22)
        self.btn_flat_info.clicked.connect(self.show_flat_info_dialog)
        flat_check_row.addWidget(self.flat_checkbox)
        flat_check_row.addWidget(self.btn_flat_info)
        flat_check_row.addStretch(1)
        layout.addLayout(flat_check_row)

        # Tombol Utama: Mulai Proses & Cancel (ringkas)
        auto_action_row = QHBoxLayout()
        auto_action_row.setSpacing(6)
        self.start_auto_process_button = QPushButton("Mulai Proses")
        self.start_auto_process_button.setObjectName("startAutoProcessButton")
        self.start_auto_process_button.setIcon(
            create_themed_vector_icon("play", night_vision=self._is_night_vision, size=15)
        )
        self.start_auto_process_button.setIconSize(QSize(15, 15))
        self.start_auto_process_button.setMinimumHeight(30)
        self.start_auto_process_button.setToolTip("Jalankan pipeline Automated Hilal Processing pada citra aktif")
        self.start_auto_process_button.setEnabled(False)
        self.start_auto_process_button.clicked.connect(self._on_start_auto_process_clicked)

        self.cancel_pipeline_button = QPushButton("Cancel")
        self.cancel_pipeline_button.setObjectName("secondaryButton")
        self.cancel_pipeline_button.setMinimumHeight(30)
        self.cancel_pipeline_button.setToolTip("Batalkan proses pipeline yang sedang berjalan")
        self.cancel_pipeline_button.setEnabled(False)
        self.cancel_pipeline_button.clicked.connect(self.cancel_automated_pipeline)

        auto_action_row.addWidget(self.start_auto_process_button, 1)
        auto_action_row.addWidget(self.cancel_pipeline_button, 0)
        layout.addLayout(auto_action_row)

        # Tombol Khusus Stacking Saja (disembunyikan dari UI visual; alur terintegrasi lewat Mulai Pemrosesan Otomatis)
        self.start_stacking_button = QPushButton("Mulai Stacking (Hanya Stacking)")
        self.start_stacking_button.setObjectName("startStackingButton")
        self.start_stacking_button.setEnabled(False)
        self.start_stacking_button.setVisible(False)
        self.start_stacking_button.clicked.connect(self._on_start_stacking_clicked)

        self.cancel_stacking_button = QPushButton("Cancel Stacking")
        self.cancel_stacking_button.setObjectName("secondaryButton")
        self.cancel_stacking_button.setEnabled(False)
        self.cancel_stacking_button.setVisible(False)
        self.cancel_stacking_button.clicked.connect(self.cancel_stacking)

        # Progress bar ramping (6 px) & status proses pipeline
        self.stacking_progress_bar = QProgressBar()
        self.stacking_progress_bar.setRange(0, 100)
        self.stacking_progress_bar.setValue(0)
        self.stacking_progress_bar.setFixedHeight(6)
        self.stacking_progress_bar.setTextVisible(False)
        self.stacking_progress_bar.setVisible(False)
        layout.addWidget(self.stacking_progress_bar)

        self.stacking_status_label = QLabel("Belum ada proses pemrosesan.")
        self.stacking_status_label.setObjectName("infoKey")
        self.stacking_status_label.setWordWrap(True)
        layout.addWidget(self.stacking_status_label)

        # =====================================================================
        # NESTED ACCORDION GROUP (Automated Image Processing Sub-sections)
        # =====================================================================
        self.nested_accordion_group = AccordionGroup(exclusive=True)

        # 1. Nested: Pengaturan Lanjutan
        self.acc_nested_adv_settings = AccordionSection("Pengaturan Lanjutan", is_nested=True)
        self.acc_nested_adv_settings.setToolTip(
            "Pengaturan Lanjutan (Advanced Settings) — Konfigurasi background extraction, enhancement, dan profil."
        )
        self.adv_settings_toggle = self.acc_nested_adv_settings.header_button

        self.adv_settings_container = QFrame()
        self.adv_settings_container.setObjectName("fullHeaderBox")
        adv_layout = QVBoxLayout(self.adv_settings_container)
        adv_layout.setContentsMargins(8, 8, 8, 8)
        adv_layout.setSpacing(6)

        # 1. Background Settings
        bg_set_lbl = QLabel("1. Background Extraction")
        bg_set_lbl.setObjectName("subSectionHeader")
        adv_layout.addWidget(bg_set_lbl)

        bg_meth_row = QHBoxLayout()
        bg_meth_lbl = QLabel("Metode:")
        bg_meth_lbl.setObjectName("infoKey")
        bg_meth_lbl.setMinimumWidth(64)
        self.adv_bg_method_combo = QComboBox()
        self.adv_bg_method_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.adv_bg_method_combo.setMinimumContentsLength(8)
        self.adv_bg_method_combo.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.adv_bg_method_combo.addItem("Polinomial 1", BackgroundModelMethod.POLYNOMIAL_DEG_1.value)
        self.adv_bg_method_combo.addItem("Polinomial 2", BackgroundModelMethod.POLYNOMIAL_DEG_2.value)
        self.adv_bg_method_combo.addItem("TPS RBF", BackgroundModelMethod.TPS_RBF.value)
        self.adv_bg_method_combo.addItem("Auto Robust RBF", BackgroundModelMethod.AUTO_ROBUST_RBF.value)
        self.adv_bg_method_combo.setCurrentIndex(0)
        self.adv_bg_method_combo.currentIndexChanged.connect(lambda: self._update_processing_accordion_summary())
        bg_meth_row.addWidget(bg_meth_lbl)
        bg_meth_row.addWidget(self.adv_bg_method_combo, 1)
        adv_layout.addLayout(bg_meth_row)

        # 2. Image Enhancement Settings
        enh_set_lbl = QLabel("2. Image Enhancement (CLAHE)")
        enh_set_lbl.setObjectName("subSectionHeader")
        adv_layout.addWidget(enh_set_lbl)

        self.adv_clahe_enable_checkbox = QCheckBox("Aktifkan CLAHE")
        self.adv_clahe_enable_checkbox.setChecked(True)
        self.adv_clahe_enable_checkbox.toggled.connect(lambda: self._update_processing_accordion_summary())
        adv_layout.addWidget(self.adv_clahe_enable_checkbox)

        enh_clip_row = QHBoxLayout()
        enh_clip_lbl = QLabel("Clip Limit:")
        enh_clip_lbl.setObjectName("infoKey")
        enh_clip_lbl.setMinimumWidth(64)
        self.adv_clahe_clip_combo = QComboBox()
        self.adv_clahe_clip_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.adv_clahe_clip_combo.setMinimumContentsLength(8)
        self.adv_clahe_clip_combo.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.adv_clahe_clip_combo.addItem("0.008 (Sangat Ringan)", 0.008)
        self.adv_clahe_clip_combo.addItem("0.012 (Ringan)", 0.012)
        self.adv_clahe_clip_combo.addItem("0.016 (Moderat)", 0.016)
        self.adv_clahe_clip_combo.addItem("0.022 (Kuat)", 0.022)
        self.adv_clahe_clip_combo.setCurrentIndex(0)
        enh_clip_row.addWidget(enh_clip_lbl)
        enh_clip_row.addWidget(self.adv_clahe_clip_combo, 1)
        adv_layout.addLayout(enh_clip_row)

        # 3. Histogram Transformation Settings
        hist_set_lbl = QLabel("3. Histogram Transformation")
        hist_set_lbl.setObjectName("subSectionHeader")
        adv_layout.addWidget(hist_set_lbl)

        hist_meth_row = QHBoxLayout()
        hist_meth_lbl = QLabel("Stretch:")
        hist_meth_lbl.setObjectName("infoKey")
        hist_meth_lbl.setMinimumWidth(64)
        self.adv_stretch_combo = QComboBox()
        self.adv_stretch_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.adv_stretch_combo.setMinimumContentsLength(8)
        self.adv_stretch_combo.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.adv_stretch_combo.addItem("Linear + MTF", StretchMethod.LINEAR_MTF.value)
        self.adv_stretch_combo.addItem("Asinh + MTF", StretchMethod.ASINH_MTF.value)
        self.adv_stretch_combo.addItem("Adaptive Asinh + MTF", StretchMethod.ADAPTIVE_ASINH_MTF.value)
        self.adv_stretch_combo.addItem("GHS + MTF", StretchMethod.GHS_MTF.value)
        self.adv_stretch_combo.setCurrentIndex(0)
        self.adv_stretch_combo.currentIndexChanged.connect(lambda: self._update_processing_accordion_summary())
        hist_meth_row.addWidget(hist_meth_lbl)
        hist_meth_row.addWidget(self.adv_stretch_combo, 1)
        adv_layout.addLayout(hist_meth_row)

        self.acc_nested_adv_settings.content_layout.addWidget(self.adv_settings_container)
        self.adv_settings_container.setVisible(True)
        self.nested_accordion_group.add_section(self.acc_nested_adv_settings)
        layout.addWidget(self.acc_nested_adv_settings)

        # 2. Nested: Kalibrasi Flat-Field (ringkas, tanpa overflow horizontal, tombol icon-only + info tergabung)
        self.acc_nested_flat_calib = AccordionSection("Kalibrasi Flat-Field", is_nested=True)
        flat_calib_box = QFrame()
        flat_calib_box.setObjectName("fullHeaderBox")
        flat_calib_layout = QVBoxLayout(flat_calib_box)
        flat_calib_layout.setContentsMargins(6, 6, 6, 6)
        flat_calib_layout.setSpacing(6)

        flat_type_row = QHBoxLayout()
        flat_type_row.setSpacing(6)
        # Dropdown Jenis Flat disembunyikan (pemilihan flat kini universal lewat 1 ikon folder)
        self.flat_input_type_combo = QComboBox()
        self.flat_input_type_combo.addItem("Single Flat", "single")
        self.flat_input_type_combo.addItem("Multi Gambar", "multi_files")
        self.flat_input_type_combo.addItem("Folder", "folder")
        self.flat_input_type_combo.addItem("Video (AVI/MP4)", "video")
        self.flat_input_type_combo.addItem("SER Video", "ser")
        self.flat_input_type_combo.setVisible(False)
        self.flat_input_type_combo.setEnabled(False)

        # Tombol Aksi Flat berbentuk ICON-ONLY seragam (32x32)
        self.select_flat_button = QPushButton("")
        self.select_flat_button.setObjectName("secondaryButton")
        self.select_flat_button.setIcon(create_themed_vector_icon("folder-open", night_vision=self._is_night_vision, size=16))
        self.select_flat_button.setIconSize(QSize(16, 16))
        self.select_flat_button.setFixedSize(32, 32)
        self.select_flat_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.select_flat_button.setToolTip("Pilih Master Flat (Single Gambar, Multi-Gambar, Video AVI/MP4/MOV, atau SER)")
        self.select_flat_button.setAccessibleName("Pilih Master Flat")
        self.select_flat_button.setEnabled(False)
        self.select_flat_button.clicked.connect(self.select_master_flat_dialog)

        # Fitur kalibrasi flat mandiri disembunyikan; kalibrasi terintegrasi di 'Mulai Proses'
        self.start_calibration_button = QPushButton("Start Calibration")
        self.start_calibration_button.setObjectName("secondaryButton")
        self.start_calibration_button.setEnabled(False)
        self.start_calibration_button.setVisible(False)
        self.start_calibration_button.clicked.connect(self.start_flat_calibration)

        self.preview_flat_button = QPushButton("")
        self.preview_flat_button.setObjectName("secondaryButton")
        self.preview_flat_button.setIcon(create_themed_vector_icon("eye", night_vision=self._is_night_vision, size=16))
        self.preview_flat_button.setIconSize(QSize(16, 16))
        self.preview_flat_button.setFixedSize(32, 32)
        self.preview_flat_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.preview_flat_button.setToolTip("Pratinjau Master Flat")
        self.preview_flat_button.setAccessibleName("Pratinjau Master Flat")
        self.preview_flat_button.setEnabled(False)
        self.preview_flat_button.clicked.connect(self.preview_master_flat)

        self.clear_flat_button = QPushButton("")
        self.clear_flat_button.setObjectName("secondaryButton")
        self.clear_flat_button.setIcon(create_themed_vector_icon("trash-2", night_vision=self._is_night_vision, size=16))
        self.clear_flat_button.setIconSize(QSize(16, 16))
        self.clear_flat_button.setFixedSize(32, 32)
        self.clear_flat_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.clear_flat_button.setToolTip("Hapus Master Flat")
        self.clear_flat_button.setAccessibleName("Hapus Master Flat")
        self.clear_flat_button.setEnabled(False)
        self.clear_flat_button.clicked.connect(self.clear_master_flat)

        flat_type_row.addWidget(self.select_flat_button)
        flat_type_row.addWidget(self.preview_flat_button)
        flat_type_row.addWidget(self.clear_flat_button)
        flat_type_row.addStretch(1)
        flat_calib_layout.addLayout(flat_type_row)

        self.flat_file_label = QLabel("Master Flat: Tidak digunakan")
        self.flat_file_label.setObjectName("infoKey")
        self.flat_file_label.setWordWrap(True)
        self.flat_file_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        flat_calib_layout.addWidget(self.flat_file_label)

        # Detail Informasi Master Flat digabungkan langsung ke dalam Kalibrasi Flat-Field (tidak bertele-tele)
        self.flat_details_container = QFrame()
        self.flat_details_container.setObjectName("fullHeaderBox")
        flat_det_layout = QVBoxLayout(self.flat_details_container)
        flat_det_layout.setContentsMargins(6, 6, 6, 6)
        flat_det_layout.setSpacing(3)

        flat_det_grid = QGridLayout()
        self._populate_key_value_grid(
            flat_det_grid,
            _PROC_FLAT_ROWS,
            key_min_width=92,
            target_keys=self._proc_keys,
            target_values=self._proc_values,
        )
        flat_det_layout.addLayout(flat_det_grid)
        flat_calib_layout.addWidget(self.flat_details_container)
        self.flat_details_container.setVisible(True)

        self.acc_nested_flat_calib.content_layout.addWidget(flat_calib_box)
        self.nested_accordion_group.add_section(self.acc_nested_flat_calib)
        layout.addWidget(self.acc_nested_flat_calib)

        # 3. Nested: Informasi Master Flat (dipertahankan hidden demi kompatibilitas atribut; isinya sudah tergabung di atas)
        self.acc_nested_flat_info = AccordionSection("Informasi Master Flat", is_nested=True)
        self.acc_nested_flat_info.setVisible(False)
        layout.addWidget(self.acc_nested_flat_info)

        # 4. Nested: Tampilan Pratinjau (Preview Controls)
        self.acc_nested_preview = AccordionSection("Tampilan Pratinjau", is_nested=True)
        self.preview_controls_box = QFrame()
        self.preview_controls_box.setObjectName("fullHeaderBox")
        prev_ctrl_layout = QVBoxLayout(self.preview_controls_box)
        prev_ctrl_layout.setContentsMargins(8, 8, 8, 8)
        prev_ctrl_layout.setSpacing(6)

        prev_ctrl_title = QLabel("TAMPILAN PRATINJAU")
        prev_ctrl_title.setObjectName("subSectionHeader")
        prev_ctrl_layout.addWidget(prev_ctrl_title)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(6)
        prev_mode_lbl = QLabel("Mode:")
        prev_mode_lbl.setObjectName("infoKey")
        prev_mode_lbl.setFixedWidth(44)
        self.preview_mode_combo = QComboBox()
        self.preview_mode_combo.addItem("Final Display (Stretch)", PreviewMode.FINAL_DISPLAY.value)
        self.preview_mode_combo.addItem("Enhanced (CLAHE)", PreviewMode.ENHANCED.value)
        self.preview_mode_combo.addItem("Background Corrected (Linear)", PreviewMode.BACKGROUND_CORRECTED.value)
        self.preview_mode_combo.addItem("Background Model", PreviewMode.BACKGROUND_MODEL.value)
        self.preview_mode_combo.addItem("Original (Sebelum Proses)", PreviewMode.ORIGINAL.value)
        self.preview_mode_combo.currentIndexChanged.connect(self._on_preview_mode_changed)

        mode_row.addWidget(prev_mode_lbl)
        mode_row.addWidget(self.preview_mode_combo, 1)
        prev_ctrl_layout.addLayout(mode_row)

        self.toggle_before_after_button = QPushButton("Before / After")
        self.toggle_before_after_button.setObjectName("toggleBeforeAfterButton")
        self.toggle_before_after_button.setIcon(
            create_themed_vector_icon("eye", night_vision=self._is_night_vision, size=15)
        )
        self.toggle_before_after_button.setIconSize(QSize(15, 15))
        self.toggle_before_after_button.setCheckable(True)
        self.toggle_before_after_button.setMinimumHeight(28)
        self.toggle_before_after_button.setToolTip("Bandingkan tampilan hasil pemrosesan dengan citra asli sebelum proses")
        self.toggle_before_after_button.clicked.connect(self._on_toggle_before_after_clicked)
        prev_ctrl_layout.addWidget(self.toggle_before_after_button)

        self.acc_nested_preview.content_layout.addWidget(self.preview_controls_box)
        self.preview_controls_box.setVisible(True)
        self.nested_accordion_group.add_section(self.acc_nested_preview)
        # Disembunyikan dari panel kanan karena Preview Layer Selector kini di Viewer Toolbar
        self.acc_nested_preview.setVisible(False)
        layout.addWidget(self.acc_nested_preview)

        # 5. Nested: Histogram Sebelum & Sesudah (disembunyikan dari UI; analisis histogram lengkap tersedia di jendela Histogram)
        self.acc_nested_histogram = AccordionSection("Histogram Sebelum & Sesudah", is_nested=True)
        self.histogram_container = QFrame()
        self.histogram_container.setObjectName("fullHeaderBox")
        hist_layout = QVBoxLayout(self.histogram_container)
        hist_layout.setContentsMargins(8, 8, 8, 8)
        hist_layout.setSpacing(4)

        hist_title = QLabel("HISTOGRAM SEBELUM & SESUDAH")
        hist_title.setObjectName("subSectionHeader")
        hist_layout.addWidget(hist_title)

        self.histogram_chart_label = QLabel()
        self.histogram_chart_label.setObjectName("histogramBox")
        self.histogram_chart_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.histogram_chart_label.setMinimumHeight(120)
        hist_layout.addWidget(self.histogram_chart_label)

        self.histogram_container.setVisible(False)
        self.acc_nested_histogram.content_layout.addWidget(self.histogram_container)
        self.acc_nested_histogram.setVisible(False)

        # 6. Nested: Hasil Pemrosesan
        self.acc_nested_results = AccordionSection("Hasil Pemrosesan", is_nested=True)
        self.stacking_result_container = QFrame()
        self.stacking_result_container.setObjectName("fullHeaderBox")
        res_layout = QVBoxLayout(self.stacking_result_container)
        res_layout.setContentsMargins(8, 8, 8, 8)
        res_layout.setSpacing(6)

        # Informasi status data sebelum proses
        pre_title = QLabel("STATUS DATA & METODE")
        pre_title.setObjectName("subSectionHeader")
        res_layout.addWidget(pre_title)

        pre_grid = QGridLayout()
        self._populate_key_value_grid(
            pre_grid,
            _PROC_INFO_ROWS,
            key_min_width=112,
            target_keys=self._proc_keys,
            target_values=self._proc_values,
        )
        res_layout.addLayout(pre_grid)

        res_title = QLabel("HASIL AKHIR PEMROSESAN")
        res_title.setObjectName("subSectionHeader")
        res_layout.addWidget(res_title)

        res_grid = QGridLayout()
        self._populate_key_value_grid(
            res_grid,
            _PROC_RESULT_ROWS,
            key_min_width=106,
            target_keys=self._proc_keys,
            target_values=self._proc_values,
        )
        res_layout.addLayout(res_grid)

        # Opsi Penyimpanan Hasil Komprehensif
        save_btn_layout = QVBoxLayout()
        save_btn_layout.setSpacing(4)

        self.save_linear_fits_button = QPushButton("Simpan Master Linear (FITS)")
        self.save_linear_fits_button.clicked.connect(lambda: self.save_pipeline_result_dialog("LINEAR_FITS"))
        self.save_linear_tiff_button = QPushButton("Simpan Master Linear (TIFF)")
        self.save_linear_tiff_button.setObjectName("secondaryButton")
        self.save_linear_tiff_button.clicked.connect(lambda: self.save_pipeline_result_dialog("LINEAR_TIFF"))
        self.save_enhanced_fits_button = QPushButton("Simpan Derived Enhanced (FITS)")
        self.save_enhanced_fits_button.setObjectName("secondaryButton")
        self.save_enhanced_fits_button.clicked.connect(lambda: self.save_pipeline_result_dialog("ENHANCED_FITS"))
        self.export_display_png_button = QPushButton("Ekspor Preview Visual (PNG)")
        self.export_display_png_button.setObjectName("secondaryButton")
        self.export_display_png_button.clicked.connect(lambda: self.save_pipeline_result_dialog("DISPLAY_PNG"))

        self.save_result_button = QPushButton("Save Result")
        self.save_result_button.setEnabled(False)
        self.save_result_button.clicked.connect(self.save_stacking_result_dialog)

        save_btn_layout.addWidget(self.save_linear_fits_button)
        save_btn_layout.addWidget(self.save_linear_tiff_button)
        save_btn_layout.addWidget(self.save_enhanced_fits_button)
        save_btn_layout.addWidget(self.export_display_png_button)
        save_btn_layout.addWidget(self.save_result_button)
        res_layout.addLayout(save_btn_layout)

        self.acc_nested_results.content_layout.addWidget(self.stacking_result_container)
        self.stacking_result_container.setVisible(True)
        self.nested_accordion_group.add_section(self.acc_nested_results)
        layout.addWidget(self.acc_nested_results)

        # Default state: semua nested accordion tertutup (Persyaratan No. 10)
        self.nested_accordion_group.collapse_all()

        # Inisialisasi ringkasan awal
        self._update_processing_accordion_summary()
        return card

    def _build_info_panel(self) -> QFrame:
        self.info_panel = QFrame()
        self.info_panel.setObjectName("infoPanel")
        self.info_panel.setMinimumWidth(340)
        self.info_panel.setMaximumWidth(450)
        self.info_panel.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Expanding,
        )

        outer_layout = QVBoxLayout(self.info_panel)
        outer_layout.setContentsMargins(12, 12, 12, 12)
        outer_layout.setSpacing(8)

        title = QLabel("INFORMASI GAMBAR")
        title.setObjectName("infoTitle")
        outer_layout.addWidget(title)

        self.info_scroll_area = QScrollArea()
        self.info_scroll_area.setObjectName("infoScrollArea")
        self.info_scroll_area.setWidgetResizable(True)
        self.info_scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.info_scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.info_scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        self.info_scroll_content = QWidget()
        self.info_scroll_content.setObjectName("infoScrollContent")
        content_layout = QVBoxLayout(self.info_scroll_content)
        content_layout.setContentsMargins(0, 0, 4, 0)
        content_layout.setSpacing(6)

        # 5 Bagian Utama Accordion (judul ringkas & bersih)
        self.section_input_sequence, self.header_input_sequence = self._create_section_card(
            "INPUT & SEQUENCE", _SECTION_A_ROWS
        )
        self.section_processing = self._build_processing_card()
        self.section_image_info, self.header_image_info = self._create_section_card(
            "INFO CITRA", _SECTION_B_ROWS
        )
        self.section_sensor_info, self.header_sensor_info = self._create_section_card(
            "SENSOR", _SECTION_C_ROWS
        )
        self.section_camera_metadata, self.header_camera_metadata = self._create_section_card(
            "Metadata RAW", _SECTION_RAW_ROWS
        )
        self.section_fits_info = self._build_fits_info_card()
        self.section_video_info, self.header_video_info = self._create_section_card(
            "Informasi Video", _SECTION_VIDEO_ROWS
        )
        self.section_ser_info, self.header_ser_info = self._create_section_card(
            "Informasi SER", _SECTION_SER_ROWS
        )

        # Accordion Utama Eksklusif: membuka satu bagian utama otomatis menutup yang lain
        self.main_accordion_group = AccordionGroup(exclusive=True)
        self.main_accordion_group.add_section(self.section_input_sequence)
        self.main_accordion_group.add_section(self.section_processing)
        self.main_accordion_group.add_section(self.section_image_info)
        self.main_accordion_group.add_section(self.section_sensor_info)
        self.main_accordion_group.add_section(self.section_camera_metadata)
        self.main_accordion_group.add_section(self.section_fits_info)
        self.main_accordion_group.add_section(self.section_video_info)
        self.main_accordion_group.add_section(self.section_ser_info)

        # Default State (Persyaratan No. 10):
        # - INPUT & SEQUENCE: Collapsed
        # - AUTOMATED IMAGE PROCESSING: Expanded
        # - IMAGE INFORMATION: Collapsed
        # - SENSOR INFORMATION: Collapsed
        # - Format metadata khusus: Collapsed & tersembunyi sampai jenis berkas dimuat
        self.section_input_sequence.set_expanded(False)
        self.section_processing.set_expanded(True)
        self.section_image_info.set_expanded(False)
        self.section_sensor_info.set_expanded(False)
        self.section_camera_metadata.set_expanded(False)
        self.section_camera_metadata.setVisible(False)
        self.section_fits_info.set_expanded(False)
        self.section_fits_info.setVisible(False)
        self.section_video_info.set_expanded(False)
        self.section_video_info.setVisible(False)
        self.section_ser_info.set_expanded(False)
        self.section_ser_info.setVisible(False)

        content_layout.addWidget(self.section_input_sequence)
        content_layout.addWidget(self.section_processing)
        content_layout.addWidget(self.section_image_info)
        content_layout.addWidget(self.section_sensor_info)
        content_layout.addWidget(self.section_camera_metadata)
        content_layout.addWidget(self.section_fits_info)
        content_layout.addWidget(self.section_video_info)
        content_layout.addWidget(self.section_ser_info)
        content_layout.addStretch(1)

        self.info_scroll_area.setWidget(self.info_scroll_content)
        outer_layout.addWidget(self.info_scroll_area, 1)
        return self.info_panel

    def _update_processing_accordion_summary(self) -> None:
        """Memperbarui teks ringkasan dinamis pada header Accordion Processing dan sub-kelompok nested-nya."""
        if not hasattr(self, "section_processing"):
            return
        prof_name = self.profile_combo.currentText().split("—")[0].strip()
        flat_str = "Flat On" if self.flat_checkbox.isChecked() else "No Flat"
        if self._last_pipeline_result is not None:
            status_str = "Selesai"
        elif self._is_pipeline_running() or self._is_stacking_running():
            status_str = "Memproses..."
        else:
            status_str = "Ready"
        self.section_processing.set_summary(f"{prof_name} | {flat_str} | {status_str}")

        if hasattr(self, "acc_nested_adv_settings"):
            bg_txt = self.adv_bg_method_combo.currentText()
            if "Polinomial Derajat 1" in bg_txt:
                bg_short = "Poly 1"
            elif "Polinomial Derajat 2" in bg_txt:
                bg_short = "Poly 2"
            elif "Thin Plate" in bg_txt:
                bg_short = "TPS RBF"
            else:
                bg_short = "Auto RBF"
            clahe_short = "CLAHE On" if self.adv_clahe_enable_checkbox.isChecked() else "CLAHE Off"
            self.acc_nested_adv_settings.set_summary(f"{bg_short} | {clahe_short}")

        if hasattr(self, "acc_nested_flat_calib"):
            if self.flat_checkbox.isChecked():
                flat_type_txt = self.flat_input_type_combo.currentText().split("(")[0].strip()
                if len(flat_type_txt) > 16:
                    flat_type_txt = flat_type_txt[:14] + ".."
                self.acc_nested_flat_calib.set_summary(flat_type_txt)
            else:
                self.acc_nested_flat_calib.set_summary("Nonaktif")

        if hasattr(self, "acc_nested_preview"):
            mode_txt = self.preview_mode_combo.currentText().split("(")[0].strip()
            self.acc_nested_preview.set_summary(mode_txt)

        if hasattr(self, "acc_nested_histogram"):
            if self._last_pipeline_result is not None and self._last_pipeline_result.histogram_result.histogram_chart_preview is not None:
                self.acc_nested_histogram.set_summary("Grafik Terkini")
            else:
                self.acc_nested_histogram.set_summary("Belum ada grafik")

        if hasattr(self, "acc_nested_results"):
            if self._last_pipeline_result is not None:
                self.acc_nested_results.set_summary(f"Selesai ({self._last_pipeline_result.profile.value})")
            elif self._last_stacking_result is not None:
                self.acc_nested_results.set_summary(f"Selesai ({self._last_stacking_result.stacked_frame_count} Frame)")
            else:
                self.acc_nested_results.set_summary("Belum diproses")

    def _set_row_visible(self, key: str, visible: bool) -> None:
        if key == "fits_full_header":
            return
        if key in self._info_keys:
            self._info_keys[key].setVisible(visible)
        if key in self._info_values:
            self._info_values[key].setVisible(visible)
        if key in self._proc_keys:
            self._proc_keys[key].setVisible(visible)
        if key in self._proc_values:
            self._proc_values[key].setVisible(visible)

    def _set_row(self, key: str, value: str, visible: bool = True) -> None:
        if key in self._info_values:
            self._info_values[key].setText(value)
        if key in self._proc_values:
            self._proc_values[key].setText(value)
        self._set_row_visible(key, visible)

    def _clear_full_fits_header_grid(self) -> None:
        for w in self._full_fits_card_widgets:
            self.fits_full_header_grid.removeWidget(w)
            w.deleteLater()
        self._full_fits_card_widgets.clear()
        self._full_fits_card_count = 0

    # ------------------------------------------------------------- aksi
    def _file_dialog_filter(self) -> str:
        """Filter dialog dibuat dinamis dari format yang didukung."""
        patterns = " ".join(f"*.{ext}" for ext in supported_extensions())
        return f"Gambar yang didukung ({patterns});;Semua file (*)"

    def open_image_dialog(self) -> None:
        """Menampilkan dialog pemilih satu berkas lalu memuat gambar yang dipilih."""
        self.log_manager.timeline_tracker.reset_for_new_source_session()
        self.log_manager.timeline_tracker.record_user_action("OPEN_IMAGE_CLICKED", module="INPUT")
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Buka Satu Gambar (Single Image)", self._last_dir, self._file_dialog_filter()
        )
        if not file_path:
            self.log_manager.timeline_tracker.record_user_action("FILE_DIALOG_CANCELLED", module="INPUT", action_result="CANCELLED")
            return
        self.log_manager.timeline_tracker.record_user_action(
            "FILE_SELECTION_COMPLETED",
            module="INPUT",
            details={"filename": Path(file_path).name},
            is_operation_trigger=True,
        )
        self._last_dir = str(Path(file_path).parent)
        self.load_path(file_path)

    def open_multiple_images_dialog(self) -> None:
        """Menampilkan dialog pemilih banyak berkas sekaligus."""
        self.log_manager.timeline_tracker.reset_for_new_source_session()
        self.log_manager.timeline_tracker.record_user_action("MULTIPLE_IMAGES_CLICKED", module="INPUT")
        file_paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Pilih Beberapa Gambar (Multiple Images)",
            self._last_dir,
            self._file_dialog_filter(),
        )
        if not file_paths:
            self.log_manager.timeline_tracker.record_user_action("FILE_DIALOG_CANCELLED", module="INPUT", action_result="CANCELLED")
            return
        self.log_manager.timeline_tracker.record_user_action(
            "FILE_SELECTION_COMPLETED",
            module="INPUT",
            details={"file_count": len(file_paths), "first_file": Path(file_paths[0]).name},
            is_operation_trigger=True,
        )
        self._last_dir = str(Path(file_paths[0]).parent)
        self.load_sequence_paths(file_paths)

    def open_folder_sequence_dialog(self) -> None:
        """Menampilkan dialog pemilih satu folder berisi urutan berkas gambar."""
        self.log_manager.timeline_tracker.reset_for_new_source_session()
        self.log_manager.timeline_tracker.record_user_action("OPEN_FOLDER_SEQUENCE_CLICKED", module="INPUT")
        folder = QFileDialog.getExistingDirectory(
            self,
            "Pilih Folder Sequence Gambar",
            self._last_dir,
        )
        if not folder:
            self.log_manager.timeline_tracker.record_user_action("FILE_DIALOG_CANCELLED", module="INPUT", action_result="CANCELLED")
            return
        self.log_manager.timeline_tracker.record_user_action(
            "FILE_SELECTION_COMPLETED",
            module="INPUT",
            details={"folder": Path(folder).name},
            is_operation_trigger=True,
        )
        self._last_dir = folder
        self.load_folder_sequence(folder)

    def _video_file_dialog_filter(self) -> str:
        """Filter dialog untuk berkas video yang didukung."""
        patterns = " ".join(f"*.{ext}" for ext in VIDEO_EXTENSIONS)
        return f"Video yang didukung ({patterns});;Semua file (*)"

    def open_video_dialog(self) -> None:
        """Menampilkan dialog pemilih berkas video (.MP4, .MOV, .AVI) lalu memuatnya."""
        self.log_manager.timeline_tracker.reset_for_new_source_session()
        self.log_manager.timeline_tracker.record_user_action("VIDEO_CLICKED", module="INPUT")
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Buka Berkas Video (.MP4, .MOV, .AVI)",
            self._last_dir,
            self._video_file_dialog_filter(),
        )
        if not file_path:
            self.log_manager.timeline_tracker.record_user_action("FILE_DIALOG_CANCELLED", module="INPUT", action_result="CANCELLED")
            return
        self.log_manager.timeline_tracker.record_user_action(
            "FILE_SELECTION_COMPLETED",
            module="INPUT",
            details={"filename": Path(file_path).name},
            is_operation_trigger=True,
        )
        self._last_dir = str(Path(file_path).parent)
        self.load_video_path(file_path)

    def open_video_placeholder(self) -> None:
        """Alias kompatibilitas yang membuka dialog pemilih berkas video."""
        self.open_video_dialog()

    def load_video_path(self, path: str | Path) -> bool:
        """Memuat berkas video ke dalam SequenceManager secara *lazy*."""
        t0 = time.perf_counter()
        p = Path(path)
        if not self.log_manager.timeline_tracker.events or self.log_manager.timeline_tracker.events[-1].action not in ("FILE_SELECTION_COMPLETED", "VIDEO_CLICKED"):
            self.log_manager.timeline_tracker.reset_for_new_source_session()
            self.log_manager.timeline_tracker.record_user_action(
                "VIDEO_CLICKED",
                module="INPUT",
                details={"filename": p.name},
                is_operation_trigger=True,
            )
        self.log_manager.timeline_tracker.record_operation_started(
            "INPUT_LOADING_STARTED",
            module="INPUT",
            details={"filename": p.name, "mode": "VIDEO"},
        )
        try:
            report = self.sequence_manager.open_video_file(p)
        except ImageReadError as err:
            self.log_manager.timeline_tracker.record_operation_failed(
                "INPUT_LOADING_FAILED",
                module="INPUT",
                reason=str(err),
            )
            self.log_manager.error(
                LogModule.INPUT,
                f"Failed to open video file '{p.name}'.",
                str(err),
                exc=err,
                operation="open_video",
            )
            self._show_error(str(err))
            return False
        self._sync_active_source_storage(p)
        self.log_manager.set_source_directory(p.parent)
        return self._finalize_sequence_open(report.warnings, elapsed_sec=time.perf_counter() - t0)

    def _ser_file_dialog_filter(self) -> str:
        """Filter dialog untuk berkas SER yang didukung."""
        patterns = " ".join(f"*.{ext}" for ext in SER_EXTENSIONS)
        return f"Berkas SER ({patterns});;Semua file (*)"

    def open_ser_dialog(self) -> None:
        """Menampilkan dialog pemilih berkas SER (.SER) lalu memuatnya."""
        self.log_manager.timeline_tracker.reset_for_new_source_session()
        self.log_manager.timeline_tracker.record_user_action("SER_CLICKED", module="INPUT")
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Buka Berkas Astronomi SER (.SER)",
            self._last_dir,
            self._ser_file_dialog_filter(),
        )
        if not file_path:
            self.log_manager.timeline_tracker.record_user_action("FILE_DIALOG_CANCELLED", module="INPUT", action_result="CANCELLED")
            return
        self.log_manager.timeline_tracker.record_user_action(
            "FILE_SELECTION_COMPLETED",
            module="INPUT",
            details={"filename": Path(file_path).name},
            is_operation_trigger=True,
        )
        self._last_dir = str(Path(file_path).parent)
        self.load_ser_path(file_path)

    def load_ser_path(
        self,
        path: str | Path,
        endianness_policy: str = "siril_default",
    ) -> bool:
        """Memuat berkas SER ke dalam SequenceManager secara *lazy*."""
        t0 = time.perf_counter()
        p = Path(path)
        if not self.log_manager.timeline_tracker.events or self.log_manager.timeline_tracker.events[-1].action not in ("FILE_SELECTION_COMPLETED", "SER_CLICKED"):
            self.log_manager.timeline_tracker.reset_for_new_source_session()
            self.log_manager.timeline_tracker.record_user_action(
                "SER_CLICKED",
                module="INPUT",
                details={"filename": p.name},
                is_operation_trigger=True,
            )
        self.log_manager.timeline_tracker.record_operation_started(
            "INPUT_LOADING_STARTED",
            module="INPUT",
            details={"filename": p.name, "mode": "SER"},
        )
        try:
            report = self.sequence_manager.open_ser_file(
                p, endianness_policy=endianness_policy
            )
        except ImageReadError as err:
            self.log_manager.timeline_tracker.record_operation_failed(
                "INPUT_LOADING_FAILED",
                module="INPUT",
                reason=str(err),
            )
            self.log_manager.error(
                LogModule.INPUT,
                f"Failed to open SER file '{p.name}'.",
                str(err),
                exc=err,
                operation="open_ser",
            )
            self._show_error(str(err))
            return False
        self._sync_active_source_storage(p)
        self.log_manager.set_source_directory(p.parent)
        return self._finalize_sequence_open(report.warnings, elapsed_sec=time.perf_counter() - t0)

    def _ask_tiff_page(self, path: Path, pages: tuple[TiffPageSummary, ...]) -> int | None:
        items = [p.label() for p in pages]
        choice, ok = QInputDialog.getItem(
            self,
            "Pilih Halaman TIFF",
            f"Berkas '{path.name}' berisi {len(pages)} halaman.\nPilih halaman yang ingin dibuka:",
            items,
            0,
            False,
        )
        if not ok or not choice:
            return None
        idx = items.index(choice)
        return pages[idx].index

    def _ask_fits_hdu(
        self,
        path: Path,
        image_hdus: tuple[FitsHduSummary, ...],
        total_hdu_count: int,
    ) -> int | None:
        items = [h.label() for h in image_hdus]
        choice, ok = QInputDialog.getItem(
            self,
            "Pilih HDU Gambar FITS",
            (
                f"Berkas FITS '{path.name}' memiliki {len(image_hdus)} HDU gambar "
                f"(dari total {total_hdu_count} HDU).\n"
                "Pilih HDU gambar yang ingin dibuka:"
            ),
            items,
            0,
            False,
        )
        if not ok or not choice:
            return None
        idx = items.index(choice)
        return image_hdus[idx].index

    def load_path(
        self,
        path: str | Path,
        page_index: int | None = None,
        hdu_index: int | None = None,
    ) -> bool:
        """Memuat satu berkas gambar (Single Image; stacking_required = False)."""
        t0 = time.perf_counter()
        path = Path(path)
        if page_index is None and hdu_index is None:
            if not self.log_manager.timeline_tracker.events or self.log_manager.timeline_tracker.events[-1].action not in ("FILE_SELECTION_COMPLETED", "OPEN_IMAGE_CLICKED"):
                self.log_manager.timeline_tracker.reset_for_new_source_session()
                self.log_manager.timeline_tracker.record_user_action(
                    "OPEN_IMAGE_CLICKED",
                    module="INPUT",
                    details={"filename": path.name},
                    is_operation_trigger=True,
                )
            self.log_manager.timeline_tracker.record_operation_started(
                "INPUT_LOADING_STARTED",
                module="INPUT",
                details={"filename": path.name, "mode": "SINGLE"},
            )
        try:
            loaded = self.sequence_manager.open_single_file(
                path, page_index=page_index, hdu_index=hdu_index
            )
        except MultiPageTiffError as multi_err:
            chosen = self._ask_tiff_page(multi_err.path, multi_err.pages)
            if chosen is None:
                return False
            return self.load_path(path, page_index=chosen)
        except MultiHduFitsError as fits_err:
            chosen_hdu = self._ask_fits_hdu(
                fits_err.path, fits_err.image_hdus, fits_err.total_hdu_count
            )
            if chosen_hdu is None:
                return False
            return self.load_path(path, hdu_index=chosen_hdu)
        except ImageReadError as err:
            self.log_manager.timeline_tracker.record_operation_failed(
                "INPUT_LOADING_FAILED",
                module="INPUT",
                reason=str(err),
            )
            self.log_manager.error(
                LogModule.INPUT,
                f"Failed to open image '{path.name}'.",
                str(err),
                exc=err,
                operation="open_single_image",
            )
            self._show_error(str(err))
            return False

        self.log_manager.clear_active_run_context()
        self._sync_active_source_storage(path)
        self.log_manager.set_source_directory(path.parent)
        self._curve_applied_in_session = False
        self._last_stacking_result = None
        self._reset_flat_on_image_change()
        self._current_file_name = loaded.info.file_name
        self._current_info = loaded.info
        self._refresh_sequence_controls()
        self._refresh_processing_controls()
        entry = self.sequence_manager.entries[0]
        self._active_original_qimage = loaded.preview.copy()
        self._original_unprocessed_qimage = loaded.preview.copy()
        self._on_the_fly_previews = {}
        self._on_the_fly_preview_arrays = {}
        self._active_raw_scientific_data = loaded.scientific_data
        self._active_demosaiced_rgb = getattr(loaded, "demosaiced_rgb", None)
        from hilalone.processing.stacking.validator import extract_frame_cfa_info

        is_cfa, cfa_pat = extract_frame_cfa_info(loaded.info)
        self._active_is_cfa_mosaic = bool(is_cfa)
        self._active_cfa_pattern_str = cfa_pat
        self._active_source_subindex_tag = (
            f"page={page_index if page_index is not None else -1};"
            f"hdu={hdu_index if hdu_index is not None else -1}"
        )
        self._ahd_view_d4 = (0, False)
        self._ahd_curves_active = False
        self._ahd_viewing_layer = "INPUT"
        self.viewer.set_image(loaded.preview, loaded.scientific_data)
        self._reset_ahd_to_off(reason=f"citra diganti ke '{loaded.info.file_name}'")
        if self.curves_window is not None and self.curves_window.isVisible():
            self.curves_window.set_source_data(loaded.scientific_data, loaded.preview, loaded.info.file_name)
        if self.info_dialog is not None and self.info_dialog.isVisible():
            self.open_image_information_dialog()
        self._show_info(loaded.info, entry)
        self.close_button.setEnabled(True)

        # Sinkronisasi Panel B (Frame List) & Panel C (Image Info)
        if hasattr(self, "panel_b"):
            self.panel_b.populate_sequence(self.sequence_manager.entries)
            self.panel_b.set_active_index(0)
        if hasattr(self, "panel_c"):
            self.panel_c.update_info(entry)

        # Logging terstruktur & update histogram jika aktif
        dt = time.perf_counter() - t0
        log_image_input_loaded(
            self.log_manager,
            loaded.info,
            input_mode_label="Single Image",
            frame_count=1,
            duration_ms=dt * 1000.0,
        )
        if self.histogram_window is not None and self.histogram_window.isVisible():
            self.histogram_window.set_image_data(loaded.scientific_data, loaded.info.file_name)

        if hasattr(self, "status_file_info"):
            self.status_file_info.setText(loaded.info.file_name)
            self.status_res_info.setText(f"{loaded.info.width} × {loaded.info.height} px")
            self.status_view_info.setText("Mode: Single Image")
        if hasattr(self, "image_action_toolbar"):
            self._refresh_image_toolbar_state()
        self.statusBar().showMessage(
            f"Single Image: {loaded.info.file_name}  |  {loaded.info.width} × {loaded.info.height} px"
        )
        return True

    def load_folder_sequence(self, folder_path: str | Path, sort_by: str = "natural") -> bool:
        """Memuat seluruh gambar yang didukung dari sebuah folder."""
        t0 = time.perf_counter()
        folder = Path(folder_path)
        if not self.log_manager.timeline_tracker.events or self.log_manager.timeline_tracker.events[-1].action not in ("FILE_SELECTION_COMPLETED", "OPEN_FOLDER_SEQUENCE_CLICKED"):
            self.log_manager.timeline_tracker.reset_for_new_source_session()
            self.log_manager.timeline_tracker.record_user_action(
                "OPEN_FOLDER_SEQUENCE_CLICKED",
                module="INPUT",
                details={"folder": folder.name},
                is_operation_trigger=True,
            )
        self.log_manager.timeline_tracker.record_operation_started(
            "INPUT_LOADING_STARTED",
            module="INPUT",
            details={"folder": folder.name, "mode": "FOLDER_SEQUENCE"},
        )
        try:
            report = self.sequence_manager.open_folder(folder, sort_by=sort_by)
        except ImageReadError as err:
            self.log_manager.timeline_tracker.record_operation_failed(
                "INPUT_LOADING_FAILED",
                module="INPUT",
                reason=str(err),
            )
            self.log_manager.error(
                LogModule.INPUT,
                f"Failed to open folder sequence '{folder.name}'.",
                str(err),
                exc=err,
                operation="open_folder_sequence",
            )
            self._show_error(str(err))
            return False
        self._sync_active_source_storage(folder)
        self.log_manager.set_source_directory(folder)
        return self._finalize_sequence_open(report.warnings, elapsed_sec=time.perf_counter() - t0)

    def load_sequence_paths(
        self,
        paths: Iterable[str | Path],
        sort_by: str = "natural",
    ) -> bool:
        """Memuat banyak berkas gambar sekaligus ke dalam SequenceManager."""
        t0 = time.perf_counter()
        raw_paths = [Path(p) for p in paths]
        if not self.log_manager.timeline_tracker.events or self.log_manager.timeline_tracker.events[-1].action not in ("FILE_SELECTION_COMPLETED", "MULTIPLE_IMAGES_CLICKED"):
            self.log_manager.timeline_tracker.reset_for_new_source_session()
            self.log_manager.timeline_tracker.record_user_action(
                "MULTIPLE_IMAGES_CLICKED",
                module="INPUT",
                details={"file_count": len(raw_paths)},
                is_operation_trigger=True,
            )
        self.log_manager.timeline_tracker.record_operation_started(
            "INPUT_LOADING_STARTED",
            module="INPUT",
            details={"file_count": len(raw_paths), "mode": "MULTIPLE_IMAGES"},
        )
        try:
            report = self.sequence_manager.open_files(raw_paths, sort_by=sort_by)
        except ImageReadError as err:
            self.log_manager.timeline_tracker.record_operation_failed(
                "INPUT_LOADING_FAILED",
                module="INPUT",
                reason=str(err),
            )
            self.log_manager.error(
                LogModule.INPUT,
                "Failed to open multiple images sequence.",
                str(err),
                exc=err,
                operation="open_multiple_images",
            )
            self._show_error(str(err))
            return False
        if raw_paths:
            self._sync_active_source_storage(raw_paths)
            eff_dir = self.storage_manager.get_source_directory() or raw_paths[0].parent
            self.log_manager.set_source_directory(eff_dir)
        return self._finalize_sequence_open(report.warnings, elapsed_sec=time.perf_counter() - t0)

    def _finalize_sequence_open(self, warnings: tuple[str, ...], elapsed_sec: float = 0.0) -> bool:
        self.log_manager.clear_active_run_context()
        self._curve_applied_in_session = False
        self._last_stacking_result = None
        self._reset_flat_on_image_change()
        self._reset_ahd_to_off(reason="sequence/berkas baru dibuka")
        self._refresh_sequence_controls()
        self._refresh_processing_controls()
        self.close_button.setEnabled(self.sequence_manager.frame_count > 0)

        target_idx = self.sequence_manager.compatibility_report.reference_frame_index
        if target_idx is None:
            target_idx = 0

        # Sinkronisasi Panel B (Frame List)
        if hasattr(self, "panel_b"):
            self.panel_b.populate_sequence(self.sequence_manager.entries)
            self.panel_b.set_active_index(target_idx)

        # Logging terstruktur input + validasi sequence
        mode_str = self._format_mode_text()
        entries = self.sequence_manager.entries
        ref_info = entries[target_idx].info if 0 <= target_idx < len(entries) else None
        if ref_info is not None:
            log_image_input_loaded(
                self.log_manager,
                ref_info,
                input_mode_label=mode_str,
                frame_count=self.sequence_manager.frame_count,
                duration_ms=elapsed_sec * 1000.0,
            )
        log_sequence_validation_report(
            self.log_manager,
            self.sequence_manager.compatibility_report,
            entries,
            input_mode=self.sequence_manager.input_mode,
            duration_ms=elapsed_sec * 1000.0,
        )

        self.select_sequence_frame(target_idx, show_error_dialog=False)

        if warnings:
            shown = "\n".join(f"• {w}" for w in warnings[:8])
            if len(warnings) > 8:
                shown += f"\n... dan {len(warnings) - 8} peringatan lainnya."
            self._show_warning(
                "Sebagian berkas di dalam sequence memiliki masalah kompatibilitas atau gagal dibaca:\n\n"
                f"{shown}\n\n"
                "Catatan: Frame berstatus TIDAK KOMPATIBEL tetap dapat dipilih pada daftar untuk dipratinjau secara individual."
            )
        return True

    def select_sequence_frame(self, index: int, show_error_dialog: bool = True) -> bool:
        """Memilih dan menampilkan pratinjau untuk frame ke-`index` secara *on-demand*."""
        entries = self.sequence_manager.entries
        if index < 0 or index >= len(entries):
            return False

        self._updating_combo = True
        self.frame_combo.setCurrentIndex(index)
        self._updating_combo = False
        self._update_nav_buttons(index, len(entries))

        entry = entries[index]
        if entry.status == FrameStatus.ERROR:
            self._active_raw_scientific_data = None
            self._active_demosaiced_rgb = None
            self._active_is_cfa_mosaic = False
            self._active_cfa_pattern_str = None
            self._ahd_view_d4 = (0, False)
            self._ahd_curves_active = False
            self._ahd_viewing_layer = "INPUT"
            self.viewer.clear_image()
            self._reset_ahd_to_off(reason=f"frame #{index + 1} gagal dimuat")
            self._show_error_entry_info(entry)
            msg = "; ".join(entry.issues) if entry.issues else "Berkas rusak atau tidak dapat dibaca."
            self.log_manager.error(
                LogModule.INPUT,
                f"Gagal memuat frame #{index + 1} ('{entry.file_name}'): {msg}",
                operation="select_sequence_frame",
                details={"frame_index": index, "filename": entry.file_name},
            )
            self.statusBar().showMessage(f"Frame [{index + 1}/{len(entries)}] GAGAL DIBACA: {entry.file_name}")
            if show_error_dialog:
                self._show_error(f"Frame [{index + 1}/{len(entries)}] '{entry.file_name}':\n{msg}")
            return False

        try:
            loaded = self.sequence_manager.load_frame(index)
        except ImageReadError as err:
            self._active_raw_scientific_data = None
            self._active_demosaiced_rgb = None
            self._active_is_cfa_mosaic = False
            self._active_cfa_pattern_str = None
            self._ahd_view_d4 = (0, False)
            self._ahd_curves_active = False
            self._ahd_viewing_layer = "INPUT"
            self.viewer.clear_image()
            self._reset_ahd_to_off(reason=f"frame #{index + 1} gagal dibaca")
            self._show_error_entry_info(entry)
            self.log_manager.error(
                LogModule.INPUT,
                f"Gagal membaca frame #{index + 1} ('{entry.file_name}').",
                str(err),
                exc=err,
                operation="load_sequence_frame",
                details={"frame_index": index, "filename": entry.file_name},
            )
            if show_error_dialog:
                self._show_error(str(err))
            return False

        updated_entry = self.sequence_manager.entries[index]
        self._current_file_name = loaded.info.file_name
        self._current_info = loaded.info
        self._active_original_qimage = loaded.preview.copy()
        self._original_unprocessed_qimage = loaded.preview.copy()
        self._on_the_fly_previews = {}
        self._on_the_fly_preview_arrays = {}
        self._active_raw_scientific_data = loaded.scientific_data
        self._active_demosaiced_rgb = getattr(loaded, "demosaiced_rgb", None)
        from hilalone.processing.stacking.validator import extract_frame_cfa_info

        is_cfa, cfa_pat = extract_frame_cfa_info(loaded.info)
        self._active_is_cfa_mosaic = bool(is_cfa)
        self._active_cfa_pattern_str = cfa_pat
        self._active_source_subindex_tag = ""
        self._ahd_view_d4 = (0, False)
        self._ahd_curves_active = False
        self._ahd_viewing_layer = "INPUT"
        self.viewer.set_image(loaded.preview, loaded.scientific_data)
        self._reset_ahd_to_off(reason=f"citra diganti ke '{loaded.info.file_name}'")
        if self.curves_window is not None and self.curves_window.isVisible():
            self.curves_window.set_source_data(loaded.scientific_data, loaded.preview, loaded.info.file_name)
        if self.info_dialog is not None and self.info_dialog.isVisible():
            self.open_image_information_dialog()
        self._show_info(loaded.info, updated_entry)

        # Sinkronisasi Panel B & C
        if hasattr(self, "panel_b"):
            self.panel_b.set_active_index(index)
        if hasattr(self, "panel_c"):
            self.panel_c.update_info(updated_entry)

        # Update histogram jika jendela histogram sedang terbuka
        if self.histogram_window is not None and self.histogram_window.isVisible():
            self.histogram_window.set_image_data(loaded.scientific_data, loaded.info.file_name)

        if hasattr(self, "status_file_info"):
            self.status_file_info.setText(loaded.info.file_name)
            self.status_res_info.setText(f"{loaded.info.width} × {loaded.info.height} px")
            self.status_view_info.setText(f"Mode: Frame [{index + 1}/{len(entries)}]")
        if hasattr(self, "image_action_toolbar"):
            self._refresh_image_toolbar_state()
        self.statusBar().showMessage(
            f"Frame [{index + 1}/{len(entries)}]: {loaded.info.file_name}  |  "
            f"{loaded.info.width} × {loaded.info.height} px  |  {updated_entry.status_badge_indonesian()}"
        )
        return True

    def show_previous_frame(self) -> None:
        idx = self.sequence_manager.current_index
        if idx > 0:
            self.select_sequence_frame(idx - 1)

    def show_next_frame(self) -> None:
        idx = self.sequence_manager.current_index
        if 0 <= idx < self.sequence_manager.frame_count - 1:
            self.select_sequence_frame(idx + 1)

    def _on_frame_combo_changed(self, index: int) -> None:
        if self._updating_combo or index < 0:
            return
        self.select_sequence_frame(index)

    def _refresh_sequence_controls(self) -> None:
        entries = self.sequence_manager.entries
        total = len(entries)
        self._updating_combo = True
        self.frame_combo.clear()
        for entry in entries:
            self.frame_combo.addItem(entry.dropdown_label(total))
        self._updating_combo = False

        has_items = total > 0
        self.frame_combo.setEnabled(has_items)
        self._update_nav_buttons(self.sequence_manager.current_index, total)

    def _update_nav_buttons(self, current_idx: int, total: int) -> None:
        self.prev_frame_button.setEnabled(total > 1 and current_idx > 0)
        self.next_frame_button.setEnabled(total > 1 and 0 <= current_idx < total - 1)

    def close_image(self) -> None:
        """Mengosongkan viewer, sequence manager, dan panel informasi (berkas di disk tidak disentuh)."""
        t0 = time.perf_counter()
        self.sequence_manager.clear()
        self.viewer.clear_image()
        self._clear_full_fits_header_grid()
        if "fits_metadata" in self._info_keys:
            self._info_keys["fits_metadata"].setText(format_metadata_label(None))
        self.header_camera_metadata.setText("Metadata RAW")
        self.header_fits_info.setText("Informasi FITS")
        self.fits_full_header_toggle.setChecked(False)
        self.fits_full_header_toggle.setIcon(
            create_themed_vector_icon("chevron-right", night_vision=self._is_night_vision, size=14)
        )
        self.fits_full_header_toggle.setText("Header FITS Lengkap")
        self.fits_full_header_container.setVisible(False)
        for key, label in self._info_values.items():
            label.setText(EMPTY_VALUE)
            self._set_row_visible(key, key not in _MULTI_ONLY_KEYS)
        self.section_camera_metadata.setVisible(False)
        self.section_fits_info.setVisible(False)
        self.section_video_info.setVisible(False)
        self.section_ser_info.setVisible(False)
        if hasattr(self, "section_input_sequence"):
            self.section_input_sequence.set_summary("")
            self.section_input_sequence.set_expanded(False)
        if hasattr(self, "section_image_info"):
            self.section_image_info.set_summary("")
            self.section_image_info.set_expanded(False)
        if hasattr(self, "section_sensor_info"):
            self.section_sensor_info.set_summary("")
            self.section_sensor_info.set_expanded(False)
        if hasattr(self, "section_video_info"):
            self.section_video_info.set_summary("")
            self.section_video_info.set_expanded(False)
        if hasattr(self, "section_ser_info"):
            self.section_ser_info.set_summary("")
            self.section_ser_info.set_expanded(False)
        if hasattr(self, "section_fits_info"):
            self.section_fits_info.set_summary("")
            self.section_fits_info.set_expanded(False)
        if hasattr(self, "section_camera_metadata"):
            self.section_camera_metadata.set_summary("")
            self.section_camera_metadata.set_expanded(False)
        if hasattr(self, "section_processing"):
            self.section_processing.set_expanded(True)
            self._update_processing_accordion_summary()
        if hasattr(self, "nested_accordion_group"):
            self.nested_accordion_group.collapse_all()
        self._last_pipeline_result = None
        self._last_stacking_result = None
        self._reset_flat_on_image_change()
        self._current_protected_roi = None
        self.viewer.set_roi_rect(None)
        self.viewer.roi_selection_enabled = False
        if hasattr(self, "roi_select_button"):
            self.roi_select_button.setChecked(False)
        if hasattr(self, "roi_clear_button"):
            self.roi_clear_button.setEnabled(False)
        if hasattr(self, "roi_status_label"):
            self.roi_status_label.setText("ROI: Tidak ada (seluruh citra disampel)")
        self.preview_controls_box.setVisible(True)
        self.histogram_container.setVisible(False)
        self.histogram_chart_label.clear()
        self.toggle_before_after_button.setChecked(False)
        self.toggle_before_after_button.setText("Before / After")
        self._is_showing_before = False
        self._active_original_qimage = None
        self._original_unprocessed_qimage = None
        self._on_the_fly_previews = {}
        self._on_the_fly_preview_arrays = {}
        self._active_raw_scientific_data = None
        self._active_demosaiced_rgb = None
        self._active_is_cfa_mosaic = False
        self._active_cfa_pattern_str = None
        self._active_source_subindex_tag = ""
        self._ahd_view_d4 = (0, False)
        self._ahd_viewing_layer = "INPUT"
        self._ahd_curves_active = False
        self._reset_ahd_on_image_closed()
        if self.curves_window is not None and self.curves_window.isVisible():
            self.curves_window.set_source_data(None, None, "Tidak ada gambar")
        self._refresh_processing_controls()
        self._refresh_sequence_controls()
        self._refresh_processing_controls()
        self.close_button.setEnabled(False)
        self._current_file_name = ""
        self._current_info = None

        # Bersihkan Panel B & Panel C
        if hasattr(self, "panel_b"):
            self.panel_b.clear()
        if hasattr(self, "panel_c"):
            self.panel_c.update_info(None)

        if self.info_dialog is not None and self.info_dialog.isVisible():
            self.info_dialog.populate_metadata([], "Tidak ada berkas aktif")

        # Reset Histogram jika aktif
        if self.histogram_window is not None and self.histogram_window.isVisible():
            self.histogram_window.set_image_data(None, "Tidak ada gambar")

        dt = time.perf_counter() - t0
        self._sync_active_source_storage(None)
        self.log_manager.set_source_directory(None)
        self.log_manager.clear_active_run_context()
        self.log_manager.info(
            LogModule.INPUT,
            "Image closed and workspace cleared.",
            format_duration(duration_s=dt),
            details={"duration_ms": round(dt * 1000.0, 3)},
        )

        if hasattr(self, "state_manager"):
            self.state_manager.transition_to(ProcessingState.IDLE)
        self._set_input_controls_enabled(True)
        if hasattr(self, "status_file_info"):
            self.status_file_info.setText("Tidak ada berkas terbuka")
            self.status_res_info.setText("-")
            self.status_view_info.setText("Mode: Normal")
            self.status_zoom_info.setText("Zoom: -")
            self.status_pixel_info.setText("")
        if hasattr(self, "image_action_toolbar"):
            self._refresh_image_toolbar_state()
        self.statusBar().showMessage(STATUS_EMPTY)

    def _format_mode_text(self) -> str:
        mode = self.sequence_manager.input_mode
        if mode == InputMode.SINGLE:
            return "Single Image"
        if mode == InputMode.MULTI:
            return "Multiple Images"
        if mode == InputMode.VIDEO:
            return "Video Sequence"
        if mode == InputMode.SER:
            return "SER Sequence"
        return EMPTY_VALUE

    def _format_sequence_summary(self, entry: SequenceFrameEntry) -> str:
        if self.sequence_manager.input_mode == InputMode.SINGLE:
            return "1 frame (berkas tunggal)"
        rep = self.sequence_manager.compatibility_report
        ready_txt = "Siap" if rep.is_ready_for_stacking else "Tidak siap"
        lines = [
            f"Frame #{entry.frame_index + 1}/{rep.total_files} [{entry.status_badge_indonesian()}]",
            f"Urutan: {self.sequence_manager.sorting_method}",
            f"Kompatibel: {rep.compatible_count} | Inkompatibel: {rep.incompatible_count} | Error: {rep.error_count}",
            f"Kesiapan struktural: {ready_txt}",
            STACKING_HONESTY_NOTE,
        ]
        if entry.issues:
            lines.append("Masalah frame ini: " + "; ".join(entry.issues))
        if entry.notes:
            lines.append("Catatan: " + "; ".join(entry.notes))
        return "\n".join(lines)

    def _populate_section_a_input_sequence(self, entry: SequenceFrameEntry) -> None:
        is_multi = self.sequence_manager.input_mode in (
            InputMode.MULTI,
            InputMode.VIDEO,
            InputMode.SER,
        )
        rep = self.sequence_manager.compatibility_report

        self._set_row("input_mode", self._format_mode_text(), visible=True)

        if not is_multi:
            self._set_row("stacking_requirement", "Tidak diperlukan", visible=True)
            for k in _MULTI_ONLY_KEYS:
                self._set_row(k, EMPTY_VALUE, visible=False)
            self._info_values["sequence_info"].setText("1 frame (berkas tunggal)")
            if hasattr(self, "section_input_sequence"):
                self.section_input_sequence.set_summary("1 Frame | Single Image")
            return

        ready_txt = "Siap" if rep.is_ready_for_stacking else "Tidak siap"
        note_lines = [STACKING_HONESTY_NOTE]
        if entry.issues:
            note_lines.append("Masalah frame aktif: " + "; ".join(entry.issues))
        if entry.notes:
            note_lines.append("Catatan frame aktif: " + "; ".join(entry.notes))

        self._set_row("frame_count", f"{rep.total_files} frame", visible=True)
        self._set_row(
            "active_frame",
            f"{entry.frame_index + 1}/{rep.total_files} ({entry.status_badge_indonesian()})",
            visible=True,
        )
        self._set_row("sort_method", self.sequence_manager.sorting_method, visible=True)
        self._set_row("compatible_count", str(rep.compatible_count), visible=True)
        self._set_row("incompatible_count", str(rep.incompatible_count), visible=True)
        self._set_row("error_count", str(rep.error_count), visible=True)
        self._set_row("stacking_requirement", "Stacking: Wajib", visible=True)
        self._set_row("structural_readiness", ready_txt, visible=True)
        self._set_row("stacking_note", "\n".join(note_lines), visible=True)
        self._set_row("sequence_info", self._format_sequence_summary(entry), visible=False)
        if hasattr(self, "section_input_sequence"):
            status_summary = "Ready" if rep.is_ready_for_stacking else "Not Ready"
            self.section_input_sequence.set_summary(
                f"{rep.total_files} Frames | {rep.compatible_count} Kompatibel | {status_summary}"
            )

    def _populate_section_b_image_info(self, info: ImageInfo) -> None:
        self._set_row("file_name", info.file_name, visible=True)
        self._set_row("file_format", info.file_format, visible=True)
        self._set_row("active_resolution", f"{info.width} × {info.height} px", visible=True)

        has_diff_full_res = (info.stored_width, info.stored_height) != (info.width, info.height)
        if has_diff_full_res:
            self._set_row(
                "full_resolution",
                f"{info.stored_width} × {info.stored_height} px",
                visible=True,
            )
        else:
            self._set_row("full_resolution", EMPTY_VALUE, visible=False)

        self._set_row("width", f"{info.width} px", visible=True)
        self._set_row("height", f"{info.height} px", visible=True)
        self._set_row("orientation", format_orientation(info), visible=True)
        if hasattr(self, "section_image_info"):
            fname = info.file_name
            if len(fname) > 18:
                fname = fname[:15] + "..."
            self.section_image_info.set_summary(f"{fname} | {info.width} × {info.height} px")

    def _populate_section_c_sensor_info(self, info: ImageInfo) -> None:
        raw_meta = info.raw_metadata
        self._set_row("channels", format_channels(info), visible=True)

        if raw_meta is not None:
            cfa_txt = raw_meta.cfa_pattern_str or RAW_UNAVAILABLE
            self._set_row("cfa_pattern", cfa_txt, visible=(cfa_txt != RAW_UNAVAILABLE))
            self._set_row("storage_dtype", info.dtype_str or "uint16", visible=True)

            wl_txt = str(raw_meta.white_level) if raw_meta.white_level is not None else RAW_UNAVAILABLE
            self._set_row("white_level", wl_txt, visible=(wl_txt != RAW_UNAVAILABLE))

            if raw_meta.black_level_per_channel:
                blk_txt = ", ".join(str(v) for v in raw_meta.black_level_per_channel)
                self._set_row("black_level", blk_txt, visible=True)
            else:
                self._set_row("black_level", EMPTY_VALUE, visible=False)
        else:
            ser_cfa = (
                info.ser_metadata.cfa_pattern_str
                if (info.ser_metadata is not None and info.ser_metadata.cfa_pattern_str)
                else None
            )
            self._set_row("cfa_pattern", ser_cfa or EMPTY_VALUE, visible=bool(ser_cfa))
            self._set_row("storage_dtype", info.dtype_str or EMPTY_VALUE, visible=bool(info.dtype_str))
            self._set_row("white_level", EMPTY_VALUE, visible=False)
            self._set_row("black_level", EMPTY_VALUE, visible=False)

        self._set_row("preview_info", format_preview_channels_and_depth(info), visible=True)
        self._set_row("bit_depth", format_bit_depth(info), visible=True)
        if hasattr(self, "section_sensor_info"):
            ch_str = "Mono" if info.channels == 1 else "RGB"
            dtype_str = info.dtype_str or "uint8"
            depth_str = f"{info.original_bit_depth}-bit" if info.original_bit_depth else ""
            summary_parts = [ch_str, dtype_str]
            if depth_str:
                summary_parts.append(depth_str)
            self.section_sensor_info.set_summary(" | ".join(summary_parts))

    def _populate_fits_full_header_cards(
        self,
        cards: list[tuple[str, str, str]],
    ) -> None:
        self._clear_full_fits_header_grid()
        self._full_fits_card_count = len(cards)
        raw_lines: list[str] = []

        for row_idx, (kw, val_str, comment_str) in enumerate(cards):
            key_lbl = QLabel(kw)
            key_lbl.setObjectName("infoKey")
            key_lbl.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            key_lbl.setMinimumWidth(84)
            key_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

            # Format EXPTIME / EXPOSURE ke tampilan '0.00 s' agar bersih dan nyaman dibaca pengguna
            disp_val = val_str
            if kw.upper() in ("EXPTIME", "EXPOSURE") and val_str:
                try:
                    sec_val = float(val_str)
                    if math.isfinite(sec_val) and sec_val >= 0.0:
                        disp_val = f"{sec_val:.2f} s"
                except (ValueError, TypeError):
                    disp_val = val_str

            if disp_val and comment_str:
                rhs = f"{disp_val}  / {comment_str}"
            elif disp_val:
                rhs = disp_val
            else:
                rhs = f"/ {comment_str}" if comment_str else ""

            val_lbl = QLabel(rhs)
            val_lbl.setObjectName("infoValue")
            val_lbl.setWordWrap(True)
            val_lbl.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            val_lbl.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Preferred,
            )
            val_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

            self.fits_full_header_grid.addWidget(key_lbl, row_idx, 0, Qt.AlignmentFlag.AlignTop)
            self.fits_full_header_grid.addWidget(val_lbl, row_idx, 1, Qt.AlignmentFlag.AlignTop)
            self._full_fits_card_widgets.extend((key_lbl, val_lbl))

            # Raw line asli tetap mempertahankan nilai presisi penuh berkas FITS asli untuk kebutuhan data/inspeksi
            if val_str and comment_str:
                raw_rhs = f"{val_str}  / {comment_str}"
            elif val_str:
                raw_rhs = val_str
            else:
                raw_rhs = f"/ {comment_str}" if comment_str else ""
            raw_lines.append(f"{kw} = {raw_rhs}")

        self.fits_full_header_raw_label.setText("\n".join(raw_lines) if raw_lines else EMPTY_VALUE)
        self._on_fits_full_header_toggled(self.fits_full_header_toggle.isChecked())

    def _populate_section_d_camera_or_fits(self, info: ImageInfo) -> None:
        if "fits_metadata" in self._info_keys:
            self._info_keys["fits_metadata"].setText(format_metadata_label(info))

        raw_meta = info.raw_metadata
        if raw_meta is not None:
            self.section_fits_info.setVisible(False)
            self.section_video_info.setVisible(False)
            self.section_ser_info.setVisible(False)
            self.header_camera_metadata.setText("Metadata RAW")
            d = raw_meta.to_display_dict()
            pairs = (
                ("camera_model", d["CAMERA"]),
                ("iso", d["ISO"]),
                ("shutter_speed", d["SHUTTER"]),
                ("aperture", d["APERTURE"]),
                ("focal_length", d["FOCAL_LENGTH"]),
                ("white_balance", d["CAMERA_WB"]),
                ("timestamp", d["TIMESTAMP"]),
            )
            for key, val in pairs:
                avail = bool(val and val != RAW_UNAVAILABLE)
                self._set_row(key, val if avail else EMPTY_VALUE, visible=avail)

            self._set_row("demosaic_note", raw_meta.demosaic_note, visible=True)
            self._set_row("fits_metadata", raw_meta.summary_text(), visible=False)
            self.section_camera_metadata.setVisible(True)
            if hasattr(self, "section_camera_metadata"):
                cam = d.get("CAMERA") or "RAW"
                if len(cam) > 18:
                    cam = cam[:15] + "..."
                iso = d.get("ISO") or ""
                summary_str = f"{cam} | ISO {iso}" if iso and iso != RAW_UNAVAILABLE else cam
                self.section_camera_metadata.set_summary(summary_str)
            return

        # Sembunyikan kartu Metadata RAW bila berkas bukan Camera RAW
        self.section_camera_metadata.setVisible(False)
        for k in (
            "camera_model",
            "iso",
            "shutter_speed",
            "aperture",
            "focal_length",
            "white_balance",
            "timestamp",
            "demosaic_note",
        ):
            self._set_row(k, EMPTY_VALUE, visible=False)

        vmeta = info.video_metadata
        if vmeta is not None:
            self._clear_full_fits_header_grid()
            self.section_fits_info.setVisible(False)
            self.section_ser_info.setVisible(False)
            self.header_video_info.setText("Informasi Video")
            dv = vmeta.to_display_dict()
            self._set_row("video_container", f"{dv['CONTAINER']} ({dv['FILE_SIZE']})", visible=True)
            self._set_row("video_stream", dv["VIDEO_STREAM"], visible=True)
            self._set_row("video_codec", dv["CODEC"], visible=True)
            pix_txt = info.decoded_pix_fmt or vmeta.pix_fmt
            self._set_row("video_pix_fmt", f"{pix_txt} ({vmeta.bits_per_component}-bit)", visible=True)
            self._set_row("video_fps", dv["FRAME_RATE"], visible=True)
            self._set_row("video_time_base", dv["TIME_BASE"], visible=True)

            if info.frame_timestamp_sec is not None and info.frame_pts is not None:
                pts_txt = f"{info.frame_timestamp_sec:.6f} s (PTS={info.frame_pts})"
            elif info.frame_pts is not None:
                pts_txt = f"PTS={info.frame_pts}"
            else:
                pts_txt = VIDEO_UNAVAILABLE
            self._set_row("video_frame_pts", pts_txt, visible=True)

            self._set_row("video_duration", dv["DURATION"], visible=True)
            self._set_row(
                "video_bit_rate",
                dv["BIT_RATE"],
                visible=(dv["BIT_RATE"] != VIDEO_UNAVAILABLE),
            )
            self._set_row(
                "video_color_meta",
                dv["COLOR_META"],
                visible=(dv["COLOR_META"] != VIDEO_UNAVAILABLE),
            )
            self._set_row("video_honesty_note", vmeta.honesty_note, visible=True)
            self._set_row("fits_metadata", vmeta.summary_text(), visible=False)
            self.section_video_info.setVisible(True)
            if hasattr(self, "section_video_info"):
                cnt = dv.get("CONTAINER", "VIDEO")
                fps = dv.get("FRAME_RATE", "")
                dur = dv.get("DURATION", "")
                parts = [cnt]
                if fps and fps != VIDEO_UNAVAILABLE:
                    parts.append(fps)
                if dur and dur != VIDEO_UNAVAILABLE:
                    parts.append(dur)
                self.section_video_info.set_summary(" | ".join(parts[:3]))
            return

        self.section_video_info.setVisible(False)
        for vk, _ in _SECTION_VIDEO_ROWS:
            self._set_row(vk, EMPTY_VALUE, visible=False)

        smeta = info.ser_metadata
        if smeta is not None:
            self._clear_full_fits_header_grid()
            self.section_fits_info.setVisible(False)
            self.header_ser_info.setText("Informasi SER")
            ds = smeta.to_display_dict()
            self._set_row("ser_file_id", ds["FILE_ID"], visible=True)
            self._set_row("ser_file_size", ds["FILE_SIZE"], visible=True)
            self._set_row("ser_color_id", ds["COLOR_ID"], visible=True)
            self._set_row(
                "ser_cfa_pattern",
                ds["CFA_PATTERN"],
                visible=bool(smeta.cfa_pattern_str),
            )
            self._set_row("ser_resolution", ds["RESOLUTION"], visible=True)
            self._set_row("ser_pixel_depth", ds["PIXEL_DEPTH"], visible=True)
            self._set_row("ser_endianness", ds["ENDIANNESS"], visible=True)
            self._set_row("ser_frame_count", ds["FRAME_COUNT"], visible=True)
            self._set_row(
                "ser_observer",
                ds["OBSERVER"],
                visible=(ds["OBSERVER"] != SER_UNAVAILABLE),
            )
            self._set_row(
                "ser_instrument",
                ds["INSTRUMENT"],
                visible=(ds["INSTRUMENT"] != SER_UNAVAILABLE),
            )
            self._set_row(
                "ser_telescope",
                ds["TELESCOPE"],
                visible=(ds["TELESCOPE"] != SER_UNAVAILABLE),
            )
            self._set_row(
                "ser_datetime_local",
                ds["DATETIME_LOCAL"],
                visible=(ds["DATETIME_LOCAL"] != SER_UNAVAILABLE),
            )
            self._set_row(
                "ser_datetime_utc",
                ds["DATETIME_UTC"],
                visible=(ds["DATETIME_UTC"] != SER_UNAVAILABLE),
            )
            self._set_row("ser_trailer_status", ds["TRAILER_STATUS"], visible=True)

            if info.frame_timestamp_utc_str is not None and info.frame_timestamp_sec is not None:
                fts_txt = (
                    f"{info.frame_timestamp_utc_str} (+{info.frame_timestamp_sec:.4f} s, "
                    f"ticks={info.frame_timestamp_ticks})"
                )
            elif info.frame_timestamp_utc_str is not None:
                fts_txt = info.frame_timestamp_utc_str
            else:
                fts_txt = SER_UNAVAILABLE
            self._set_row("ser_frame_timestamp", fts_txt, visible=True)
            self._set_row("ser_honesty_note", smeta.honesty_note, visible=True)
            self._set_row("fits_metadata", smeta.summary_text(), visible=False)
            self.section_ser_info.setVisible(True)
            if hasattr(self, "section_ser_info"):
                fc = ds.get("FRAME_COUNT", "")
                depth = ds.get("PIXEL_DEPTH", "")
                parts = ["SER"]
                if fc:
                    parts.append(f"{fc} Frames")
                if depth:
                    parts.append(depth)
                self.section_ser_info.set_summary(" | ".join(parts))
            return

        self.section_ser_info.setVisible(False)
        for sk, _ in _SECTION_SER_ROWS:
            self._set_row(sk, EMPTY_VALUE, visible=False)

        fh = info.fits_header
        if fh is not None:
            self.header_fits_info.setText("Informasi FITS")
            d_fits = fh.to_display_dict()
            extra_kw, all_cards = _read_fits_header_cards_readonly(info.path, info.hdu_index)

            def _req(val: str) -> str:
                return val if (val and val != FITS_UNAVAILABLE) else FITS_UNAVAILABLE

            # Sub-kelompok A: STRUKTUR DATA
            self._set_row("fits_bitpix", _req(d_fits["BITPIX"]), visible=True)
            self._set_row("fits_naxis", _req(d_fits["NAXIS"]), visible=True)
            self._set_row("fits_naxis1", _req(d_fits["NAXIS1"]), visible=True)
            self._set_row("fits_naxis2", _req(d_fits["NAXIS2"]), visible=True)
            self._set_row("fits_bscale", _req(d_fits["BSCALE"]), visible=True)
            self._set_row("fits_bzero", _req(d_fits["BZERO"]), visible=True)
            blank_val = extra_kw.get("BLANK")
            self._set_row("fits_blank", blank_val or EMPTY_VALUE, visible=bool(blank_val))

            # Sub-kelompok B: Informasi Observasi
            self._set_row("fits_date_obs", _req(d_fits["DATE-OBS"]), visible=True)
            date_val = extra_kw.get("DATE")
            self._set_row("fits_date", date_val or EMPTY_VALUE, visible=bool(date_val))
            time_obs_val = extra_kw.get("TIME-OBS")
            self._set_row("fits_time_obs", time_obs_val or EMPTY_VALUE, visible=bool(time_obs_val))
            self._set_row("fits_exptime", format_exposure_time(fh.exptime), visible=True)
            self._set_row("fits_gain", _req(d_fits["GAIN"]), visible=True)
            filter_val = extra_kw.get("FILTER")
            self._set_row("fits_filter", filter_val or EMPTY_VALUE, visible=bool(filter_val))
            object_val = extra_kw.get("OBJECT")
            self._set_row("fits_object", object_val or EMPTY_VALUE, visible=bool(object_val))

            # Sub-kelompok C: INFORMASI INSTRUMEN
            self._set_row("fits_instrume", _req(d_fits["INSTRUME"]), visible=True)
            self._set_row("fits_telescop", _req(d_fits["TELESCOP"]), visible=True)
            observer_val = extra_kw.get("OBSERVER")
            self._set_row("fits_observer", observer_val or EMPTY_VALUE, visible=bool(observer_val))
            detector_val = extra_kw.get("DETECTOR")
            self._set_row("fits_detector", detector_val or EMPTY_VALUE, visible=bool(detector_val))

            # Header FITS Lengkap (Collapsible)
            self._populate_fits_full_header_cards(all_cards)

            self._set_row("fits_metadata", fh.summary_text(), visible=False)
            self.section_fits_info.setVisible(True)
            if hasattr(self, "section_fits_info"):
                bitpix_val = _req(d_fits["BITPIX"])
                dim_str = f"{d_fits.get('NAXIS1', '')} × {d_fits.get('NAXIS2', '')}"
                parts = ["FITS"]
                if bitpix_val and bitpix_val != FITS_UNAVAILABLE:
                    parts.append(f"{bitpix_val}-bit")
                if dim_str and dim_str != " × ":
                    parts.append(dim_str)
                self.section_fits_info.set_summary(" | ".join(parts))
        else:
            self._clear_full_fits_header_grid()
            self._set_row("fits_metadata", EMPTY_VALUE, visible=False)
            self.section_fits_info.setVisible(False)

    def _show_info(self, info: ImageInfo, entry: SequenceFrameEntry) -> None:
        self._populate_section_a_input_sequence(entry)
        self._populate_section_b_image_info(info)
        self._populate_section_c_sensor_info(info)
        self._populate_section_d_camera_or_fits(info)

    def _show_error_entry_info(self, entry: SequenceFrameEntry) -> None:
        self._clear_full_fits_header_grid()
        if "fits_metadata" in self._info_keys:
            self._info_keys["fits_metadata"].setText(format_metadata_label(None))
        for key, label in self._info_values.items():
            label.setText(EMPTY_VALUE)
        self._populate_section_a_input_sequence(entry)
        self._set_row("file_name", entry.file_name, visible=True)
        self._set_row("file_format", "GAGAL DIBACA", visible=True)
        if hasattr(self, "section_image_info"):
            self.section_image_info.set_summary(f"{entry.file_name} | Gagal Dibaca")
        self.section_camera_metadata.setVisible(False)
        self.section_fits_info.setVisible(False)
        self.section_video_info.setVisible(False)
        self.section_ser_info.setVisible(False)
        self._refresh_processing_controls()

    def _show_error(self, message: str) -> None:
        """Menampilkan pesan galat kepada pengguna (dipisah agar mudah diuji)."""
        QMessageBox.warning(self, "Gagal membuka gambar", message)

    def _show_warning(self, message: str) -> None:
        """Menampilkan peringatan sequence kepada pengguna (dipisah agar mudah diuji)."""
        QMessageBox.warning(self, "Peringatan Sequence", message)

    # ------------------------------------------------- IMAGE PROCESSING (STACKING)
    def selected_stacking_profile(self) -> StackingProfile:
        """Mengembalikan profil stacking yang dipilih pada dropdown (default: Basic)."""
        raw_val = self.profile_combo.currentData()
        if isinstance(raw_val, StackingProfile):
            return raw_val
        if isinstance(raw_val, str):
            for p in StackingProfile:
                if p.value == raw_val:
                    return p
        return StackingProfile.BASIC

    def set_stacking_profile(self, profile: StackingProfile | str) -> None:
        """Mengatur pilihan profil stacking pada dropdown."""
        target = profile.value if isinstance(profile, StackingProfile) else str(profile).strip().upper()
        for idx in range(self.profile_combo.count()):
            if self.profile_combo.itemData(idx) == target:
                self.profile_combo.setCurrentIndex(idx)
                return
        self.profile_combo.addItem(target, target)
        self.profile_combo.setCurrentIndex(self.profile_combo.count() - 1)

    def _on_profile_combo_changed(self, _index: int) -> None:
        self._refresh_processing_controls()

    def _reset_flat_on_image_change(self) -> None:
        """Mereset status & informasi kalibrasi Master Flat secara otomatis saat berganti citra."""
        if hasattr(self, "flat_checkbox") and self.flat_checkbox.isChecked():
            self.flat_checkbox.blockSignals(True)
            self.flat_checkbox.setChecked(False)
            self.flat_checkbox.blockSignals(False)
        self.clear_master_flat()

    def _on_flat_checkbox_toggled(self, checked: bool) -> None:
        self.log_manager.timeline_tracker.record_user_action(
            "APPLY_FLAT_ENABLED" if checked else "APPLY_FLAT_DISABLED",
            module="CALIBRATION",
            details={"enabled": bool(checked)},
        )
        if not checked:
            self.clear_master_flat()
        is_running = self._is_stacking_running() or self._is_pipeline_running()
        self.flat_input_type_combo.setEnabled(checked and not is_running)
        self.select_flat_button.setEnabled(checked and not is_running)
        has_flat = self._loaded_master_flat is not None
        has_frames = self.sequence_manager.frame_count > 0
        self.start_calibration_button.setEnabled(checked and has_flat and has_frames and not is_running)
        self.preview_flat_button.setEnabled(checked and has_flat and not is_running)
        self.clear_flat_button.setEnabled(checked and has_flat and not is_running)
        self._refresh_processing_controls()

    def _all_flat_file_dialog_filter(self) -> str:
        """Filter dialog lengkap yang mencakup seluruh format Master Flat (Gambar, Video, & SER)."""
        img_exts = " ".join(f"*.{ext}" for ext in supported_extensions())
        vid_exts = " ".join(f"*.{ext}" for ext in VIDEO_EXTENSIONS)
        ser_exts = " ".join(f"*.{ext}" for ext in SER_EXTENSIONS)
        all_exts = f"{img_exts} {vid_exts} {ser_exts}".strip()
        return (
            f"Semua Format Master Flat ({all_exts});;"
            f"Single Master Flat Gambar ({img_exts});;"
            f"Video Flat ({vid_exts});;"
            f"SER Flat ({ser_exts});;"
            "Semua file (*)"
        )

    def select_master_flat_dialog(self) -> None:
        """Dialog universal pemilih Master Flat: otomatis mendeteksi Single, Multi-Gambar, Video, atau SER."""
        file_paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Pilih Master Flat (Single Gambar, Multi-Gambar, Video AVI/MP4/MOV, atau SER)",
            self._last_dir,
            self._all_flat_file_dialog_filter(),
        )
        if not file_paths:
            return
        self._last_dir = str(Path(file_paths[0]).parent)
        if len(file_paths) > 1:
            self.set_master_flat_sequence(file_paths, source_kind="files")
            return

        single_path = Path(file_paths[0])
        ext = single_path.suffix.lower().lstrip(".")
        if ext in VIDEO_EXTENSIONS:
            self.set_master_flat_sequence(str(single_path), source_kind="video")
        elif ext in SER_EXTENSIONS:
            self.set_master_flat_sequence(str(single_path), source_kind="ser")
        else:
            self.set_master_flat_path(str(single_path))

    def set_master_flat_path(
        self,
        path: str | Path | None,
        *,
        page_index: int | None = None,
        hdu_index: int | None = None,
    ) -> bool:
        """Memuat Single Master Flat (atau file Video/SER flat) secara terprogram atau dari dialog."""
        if path is None:
            self.clear_master_flat()
            return False

        t0 = time.perf_counter()
        p = Path(path)
        self.log_manager.timeline_tracker.record_user_action(
            "FLAT_FILE_SELECTED",
            module="FLAT",
            details={"filename": p.name},
            is_operation_trigger=True,
        )
        self.log_manager.timeline_tracker.record_operation_started(
            "MASTER_FLAT_GENERATION_STARTED",
            module="FLAT",
            details={"filename": p.name},
        )
        try:
            from hilalone.processing.stacking import load_master_flat_auto

            loaded_flat = load_master_flat_auto(
                p,
                page_index=page_index,
                hdu_index=hdu_index,
            )
        except MultiPageTiffError as multi_err:
            chosen = self._ask_tiff_page(multi_err.path, multi_err.pages)
            if chosen is None:
                return False
            return self.set_master_flat_path(p, page_index=chosen)
        except MultiHduFitsError as fits_err:
            chosen_hdu = self._ask_fits_hdu(
                fits_err.path, fits_err.image_hdus, fits_err.total_hdu_count
            )
            if chosen_hdu is None:
                return False
            return self.set_master_flat_path(p, hdu_index=chosen_hdu)
        except (StackingError, ImageReadError) as err:
            self.log_manager.error(
                LogModule.FLAT,
                f"Failed to load Master Flat '{p.name}'.",
                str(err),
                exc=err,
                operation="load_master_flat",
                suggested_action="Pastikan berkas Master Flat memiliki pencahayaan positif dan format yang didukung.",
            )
            self._show_error(str(err))
            return False

        self._apply_loaded_master_flat(
            loaded_flat,
            primary_path=p,
            duration_ms=(time.perf_counter() - t0) * 1000.0,
        )
        return True

    def set_master_flat_sequence(
        self,
        source: str | Path | Iterable[str | Path] | SequenceManager,
        *,
        source_kind: str = "auto",
        endianness_policy: str = "siril_default",
    ) -> bool:
        """Membuat dan menetapkan Master Flat dari sequence frame flat (Multiple Images, Folder, Video, SER)."""
        t0 = time.perf_counter()
        try:
            from hilalone.processing.stacking import load_master_flat_from_sequence

            loaded_flat = load_master_flat_from_sequence(
                source,
                source_kind=source_kind,
                endianness_policy=endianness_policy,
            )
        except (StackingError, ImageReadError) as err:
            self.log_manager.error(
                LogModule.FLAT,
                "Failed to generate Master Flat from sequence.",
                str(err),
                exc=err,
                operation="load_master_flat_sequence",
                suggested_action="Pastikan seluruh frame di dalam sequence flat berukuran seragam dan memiliki pencahayaan homogen.",
            )
            self._show_error(str(err))
            return False

        primary = loaded_flat.source_paths[0] if loaded_flat.source_paths else None
        self._apply_loaded_master_flat(
            loaded_flat,
            primary_path=primary,
            duration_ms=(time.perf_counter() - t0) * 1000.0,
        )
        return True

    def _apply_loaded_master_flat(
        self,
        loaded_flat: LoadedMasterFlat,
        *,
        primary_path: Path | None = None,
        duration_ms: float = 0.0,
    ) -> None:
        self._loaded_master_flat = loaded_flat
        self._master_flat_path = primary_path
        if primary_path is not None:
            self._last_dir = str(primary_path.parent if primary_path.is_file() else primary_path)
        self.flat_checkbox.setChecked(True)
        self.flat_file_label.setText(f"Master Flat: {loaded_flat.source_description}")
        is_running = self._is_stacking_running()
        self.preview_flat_button.setEnabled(not is_running)
        self.clear_flat_button.setEnabled(not is_running)
        self._refresh_processing_controls()

        compat = self._evaluate_current_flat_compatibility()
        log_master_flat_prepared(
            self.log_manager,
            loaded_flat,
            compat=compat,
            light_frame_count=self.sequence_manager.frame_count,
            duration_ms=duration_ms,
        )

        if loaded_flat.warnings:
            self._show_warning(
                "Peringatan Master Flat:\n\n" + "\n".join(f"• {w}" for w in loaded_flat.warnings)
            )

    def preview_master_flat(self) -> bool:
        """Menampilkan pratinjau Master Flat yang sedang dipilih pada ImageViewer."""
        if self._loaded_master_flat is None:
            self._show_error("Belum ada Master Flat yang dipilih untuk dipratinjau.")
            return False
        self.viewer.set_image(self._loaded_master_flat.preview)
        self.log_manager.info(
            LogModule.DISPLAY,
            f"Displaying Master Flat preview: {self._loaded_master_flat.source_description}",
        )
        self.statusBar().showMessage(
            f"Preview Master Flat: {self._loaded_master_flat.source_description}  |  "
            f"{self._loaded_master_flat.width} × {self._loaded_master_flat.height} px  |  "
            f"{self._loaded_master_flat.flat_format}"
        )
        return True

    def start_flat_calibration(self) -> bool:
        """Menjalankan kalibrasi Master Flat secara langsung pada sequence aktif tanpa preflight checks."""
        if self._loaded_master_flat is None:
            self._show_error("Pilih berkas atau sequence Master Flat terlebih dahulu.")
            return False

        if self.sequence_manager.frame_count == 0:
            self._show_error("Buka citra atau sequence light frame terlebih dahulu.")
            return False

        self._set_input_controls_enabled(False)
        self.stacking_progress_bar.setVisible(True)
        self.stacking_progress_bar.setValue(0)
        self.stacking_status_label.setText("Menjalankan Flat Calibration secara langsung...")
        self.statusBar().showMessage("Menerapkan koreksi Master Flat...")

        self.log_manager.section("FLAT FIELD CALIBRATION", module=LogModule.CALIBRATION)
        self.log_manager.info(
            LogModule.CALIBRATION,
            "Flat Calibration: ENABLED.",
            details={
                "light_frames": self.sequence_manager.frame_count,
                "flat_frames": self._loaded_master_flat.frame_count,
                "flat_source": self._loaded_master_flat.source_description,
            },
        )

        t0 = time.perf_counter()
        try:
            from PySide6.QtCore import QCoreApplication
            from hilalone.input_manager.preview_builder import array_to_preview_qimage
            from hilalone.processing.stacking.flat_calibration import run_flat_calibration_on_sequence

            def _prog(cur: int, tot: int, msg: str) -> None:
                pct = int(round(100.0 * cur / max(1, tot)))
                self.stacking_progress_bar.setValue(pct)
                self.stacking_status_label.setText(msg)
                self.log_manager.progress(
                    LogModule.CALIBRATION,
                    cur,
                    tot,
                    f"{pct}% completed ({cur}/{tot} light frames calibrated).",
                    operation="flat_calibration",
                )
                QCoreApplication.processEvents()

            calibrated_frames, report = run_flat_calibration_on_sequence(
                self.sequence_manager,
                self._loaded_master_flat,
                progress_callback=_prog,
            )
            self._last_calibrated_frames = calibrated_frames
            dt_flat = time.perf_counter() - t0

            self.stacking_progress_bar.setValue(100)
            self.stacking_status_label.setText(
                f"Kalibrasi Flat selesai: {len(calibrated_frames)} frame berhasil dikalibrasi "
                f"({report.normalization_method})."
            )
            self.log_manager.success(
                LogModule.CALIBRATION,
                "Flat Calibration completed successfully.",
                f"{len(calibrated_frames)} frames calibrated ({report.normalization_method}) | {format_duration(duration_s=dt_flat)}",
                details={
                    "calibrated_frames": len(calibrated_frames),
                    "normalization": report.normalization_method,
                    "invalid_pixels": report.invalid_pixel_count,
                    "duration_ms": round(dt_flat * 1000.0, 3),
                },
            )
            if calibrated_frames:
                prev = array_to_preview_qimage(calibrated_frames[0])
                self.viewer.set_image(prev)
            self.statusBar().showMessage(
                f"Flat Calibration selesai: {len(calibrated_frames)} frame dikalibrasi."
            )
            return True
        except Exception as exc:
            self.stacking_status_label.setText(f"Kalibrasi Flat gagal: {exc}")
            self.log_manager.error(
                LogModule.CALIBRATION,
                f"Flat Calibration failed: {exc}",
                exc=exc,
                operation="flat_calibration",
                suggested_action="Periksa kesesuaian dimensi dan jumlah kanal antara Light frame dan Master Flat.",
            )
            self._show_error(f"Gagal menjalankan Kalibrasi Flat: {exc}")
            return False
        finally:
            self._set_input_controls_enabled(True)
            self._refresh_processing_controls(preserve_status_label=True)

    def clear_master_flat(self) -> None:
        """Menghapus pilihan berkas/sequence Master Flat beserta seluruh informasi detailnya."""
        had_flat = self._loaded_master_flat is not None
        self._loaded_master_flat = None
        self._master_flat_path = None
        self.flat_file_label.setText("Master Flat: Tidak digunakan")
        for key, _lbl in _PROC_FLAT_ROWS:
            if key in self._proc_values:
                self._proc_values[key].setText(EMPTY_VALUE)
        self.preview_flat_button.setEnabled(False)
        self.clear_flat_button.setEnabled(False)
        self._refresh_processing_controls()
        if had_flat:
            self.log_manager.info(LogModule.FLAT, "Master Flat selection cleared by user.")

    def _evaluate_current_flat_compatibility(self) -> FlatCompatibilityCheckResult | None:
        """Memeriksa kompatibilitas Master Flat yang sedang dimuat terhadap sequence light frame aktif."""
        if self._loaded_master_flat is None:
            return None
        if (
            self.sequence_manager.frame_count == 0
            or not self.sequence_manager.stacking_required
            or self.sequence_manager.compatibility_report.compatible_count == 0
        ):
            return None

        ref_idx = self.sequence_manager.compatibility_report.reference_frame_index
        if ref_idx is None:
            ref_idx = 0
        entries = self.sequence_manager.entries
        if not (0 <= ref_idx < len(entries)):
            return None
        ref_info = entries[ref_idx].info
        if ref_info is None:
            return None

        from hilalone.processing.stacking import check_flat_compatibility
        from hilalone.processing.stacking.validator import extract_frame_cfa_info

        ref_is_cfa, ref_cfa_pat = extract_frame_cfa_info(ref_info)
        return check_flat_compatibility(
            self._loaded_master_flat,
            expected_height=ref_info.height,
            expected_width=ref_info.width,
            expected_channels=ref_info.channels or 1,
            expected_is_cfa=ref_is_cfa,
            expected_cfa_pattern=ref_cfa_pat,
            reference_bit_depth=ref_info.original_bit_depth,
            reference_orientation=ref_info.exif_orientation,
            reference_info=ref_info,
        )

    def _update_flat_details_section(
        self,
        compat: FlatCompatibilityCheckResult | None,
    ) -> None:
        """Memperbarui kotak 'INFORMASI MASTER FLAT' pada panel Image Processing."""
        lf = self._loaded_master_flat
        if lf is None:
            self.flat_details_container.setVisible(False)
            if hasattr(self, "acc_nested_flat_info"):
                self.acc_nested_flat_info.set_summary("Tidak digunakan")
                self.acc_nested_flat_info.set_expanded(False)
            for k, _ in _PROC_FLAT_ROWS:
                self._set_row(k, EMPTY_VALUE, visible=False)
            return

        if lf.is_cfa_mosaic:
            ch_txt = f"1 kanal (Bayer CFA: {lf.cfa_pattern_str or 'Mosaic'})"
        elif lf.channels == 1:
            ch_txt = "1 kanal (Monokrom)"
        else:
            ch_txt = f"{lf.channels} kanal (RGB)"

        bd_txt = f"{lf.bit_depth}-bit" if lf.bit_depth is not None else lf.dtype_str
        meta_txt = (
            f"{lf.flat_format} | {lf.width}×{lf.height} px | {ch_txt} | "
            f"dtype: {lf.dtype_str} ({bd_txt})"
        )

        from hilalone.processing.stacking.flat_calibration import compute_flat_pixel_statistics

        (
            med_val,
            _mean_val,
            inv_count,
            zero_neg_count,
            non_finite_count,
            sat_count,
            _inv_mask,
        ) = compute_flat_pixel_statistics(
            lf.scientific_data,
            saturation_ceiling=lf.saturation_ceiling,
            is_cfa_mosaic=lf.is_cfa_mosaic,
        )

        if compat is None:
            compat_txt = "Menunggu sequence light frame dibuka untuk verifikasi kompatibilitas"
        elif compat.is_compatible:
            compat_txt = "KOMPATIBEL (Dimensi, kanal, dan domain sensor cocok)"
        else:
            compat_txt = compat.status_text

        from hilalone.processing.stacking.flat_calibration import NORMALIZATION_FORMULA_TEXT

        norm_txt = f"Siap ({NORMALIZATION_FORMULA_TEXT} | Median awal: {med_val:.4g})"
        inv_txt = (
            f"{inv_count} piksel (Nol/Negatif: {zero_neg_count}, "
            f"NaN/Inf: {non_finite_count}, Saturated: {sat_count})"
        )

        self._set_row("flat_source_info", lf.source_description, visible=True)
        self._set_row("flat_format_meta", meta_txt, visible=True)
        self._set_row("flat_compat_status", compat_txt, visible=True)
        self._set_row("flat_norm_status", norm_txt, visible=True)
        self._set_row("flat_invalid_pixels", inv_txt, visible=True)
        self.flat_details_container.setVisible(True)
        if hasattr(self, "acc_nested_flat_info"):
            badge = "KOMPATIBEL" if (compat and compat.is_compatible) else "INKOMPATIBEL"
            self.acc_nested_flat_info.set_summary(f"{lf.flat_format} | {badge}")

    def _is_stacking_running(self) -> bool:
        return self._stacking_worker is not None and self._stacking_worker.isRunning()

    def _is_pipeline_running(self) -> bool:
        return self._pipeline_worker is not None and self._pipeline_worker.isRunning()

    def _on_adv_settings_toggled(self, checked: bool) -> None:
        if hasattr(self, "acc_nested_adv_settings"):
            self.acc_nested_adv_settings.set_expanded(checked)

    def _on_roi_select_button_clicked(self, checked: bool) -> None:
        self.viewer.roi_selection_enabled = checked
        if checked:
            self.statusBar().showMessage(
                "Mode Wilayah Proteksi (ROI) aktif: Seret mouse pada gambar untuk menandai area sabit."
            )
        else:
            self.statusBar().showMessage("Mode Wilayah Proteksi dinonaktifkan.")

    def _on_roi_selected_from_viewer(self, x: int, y: int, w: int, h: int) -> None:
        self._current_protected_roi = ProtectedRegionROI(
            shape_type="RECTANGLE",
            rect=(x, y, w, h),
            label=f"ROI ({w}×{h} px)",
        )
        if hasattr(self, "roi_status_label"):
            self.roi_status_label.setText(f"ROI: x={x}, y={y}, {w}×{h} px (Terlindungi)")
        if hasattr(self, "roi_clear_button"):
            self.roi_clear_button.setEnabled(True)
        if hasattr(self, "roi_select_button"):
            self.roi_select_button.setChecked(False)
        self.viewer.roi_selection_enabled = False
        self.statusBar().showMessage(f"Wilayah proteksi ditetapkan: x={x}, y={y}, {w}×{h} px.")

    def clear_protected_roi(self) -> None:
        self._current_protected_roi = None
        self.viewer.set_roi_rect(None)
        self.viewer.roi_selection_enabled = False
        if hasattr(self, "roi_select_button"):
            self.roi_select_button.setChecked(False)
        if hasattr(self, "roi_clear_button"):
            self.roi_clear_button.setEnabled(False)
        if hasattr(self, "roi_status_label"):
            self.roi_status_label.setText("ROI: Tidak ada (seluruh citra disampel)")
        self.statusBar().showMessage("Wilayah proteksi dihapus.")

    def selected_processing_profile(self) -> ProcessingProfile:
        """Mengembalikan profil pemrosesan otomatis yang dipilih pada dropdown (default: Basic)."""
        raw_val = self.profile_combo.currentData()
        if isinstance(raw_val, ProcessingProfile):
            return raw_val
        if isinstance(raw_val, str):
            for p in ProcessingProfile:
                if p.value == raw_val:
                    return p
        return ProcessingProfile.BASIC

    def set_processing_profile(self, profile: ProcessingProfile | str) -> None:
        """Mengatur pilihan profil pemrosesan pada dropdown."""
        target = profile.value if isinstance(profile, ProcessingProfile) else str(profile).strip().upper()
        for idx in range(self.profile_combo.count()):
            if self.profile_combo.itemData(idx) == target:
                self.profile_combo.setCurrentIndex(idx)
                return
        self.profile_combo.addItem(target, target)
        self.profile_combo.setCurrentIndex(self.profile_combo.count() - 1)

    def _get_or_compute_preview_for_mode(self, mode: PreviewMode) -> Any:
        """Mengambil preview dari pipeline result jika ada, atau menghitung preview on-the-fly."""
        # 1. Jika ada hasil pipeline resmi, gunakan preview yang sudah ada
        if self._last_pipeline_result is not None:
            prev = self._last_pipeline_result.previews.get(mode)
            if prev is not None and not prev.isNull():
                return prev

        # 2. Jika belum ada pipeline result, ambil dari data aktif saat ini
        raw_data = self._get_current_active_scientific_data()
        if raw_data is None:
            return self.viewer.source_qimage()

        if mode == PreviewMode.ORIGINAL:
            if hasattr(self, "_original_unprocessed_qimage") and self._original_unprocessed_qimage is not None:
                return self._original_unprocessed_qimage
            if hasattr(self, "_active_original_qimage") and self._active_original_qimage is not None:
                return self._active_original_qimage
            from hilalone.input_manager.preview_builder import array_to_preview_qimage
            return array_to_preview_qimage(raw_data)

        if not hasattr(self, "_on_the_fly_previews"):
            self._on_the_fly_previews = {}
        if not hasattr(self, "_on_the_fly_preview_arrays"):
            self._on_the_fly_preview_arrays = {}

        if mode in self._on_the_fly_previews:
            return self._on_the_fly_previews[mode]

        prof = self.selected_processing_profile()
        try:
            if mode == PreviewMode.FINAL_DISPLAY:
                from hilalone.processing.histogram_engine import run_histogram_transformation
                res = run_histogram_transformation(raw_data, config=prof)
                self._on_the_fly_previews[mode] = res.display_preview
                self._on_the_fly_preview_arrays[mode] = res.display_data
                return res.display_preview
            elif mode == PreviewMode.ENHANCED:
                from hilalone.processing.enhancement_engine import run_image_enhancement
                res = run_image_enhancement(raw_data, config=prof)
                self._on_the_fly_previews[mode] = res.enhanced_preview
                self._on_the_fly_preview_arrays[mode] = res.enhanced_data
                return res.enhanced_preview
            elif mode == PreviewMode.BACKGROUND_MODEL:
                from hilalone.processing.background_engine import run_background_extraction
                res = run_background_extraction(raw_data, config=prof)
                self._on_the_fly_previews[mode] = res.model_preview
                self._on_the_fly_preview_arrays[mode] = res.background_model
                return res.model_preview
            elif mode == PreviewMode.BACKGROUND_CORRECTED:
                from hilalone.processing.background_engine import run_background_extraction
                res = run_background_extraction(raw_data, config=prof)
                self._on_the_fly_previews[mode] = res.corrected_preview
                self._on_the_fly_preview_arrays[mode] = res.linear_corrected_data
                return res.corrected_preview
        except Exception as exc:
            if hasattr(self, "log_manager"):
                self.log_manager.warning("PREVIEW", "Kalkulasi Pratinjau", f"Gagal menghitung pratinjau mode {mode.value}: {exc}")

        return self.viewer.source_qimage()

    def _select_preview_layer_from_toolbar(self, mode_val: str) -> None:
        """Memilih mode pratinjau dari dropdown Preview Layer pada Viewer Toolbar."""
        if self._is_showing_before:
            self._is_showing_before = False
            if hasattr(self, "toggle_before_after_button"):
                self.toggle_before_after_button.blockSignals(True)
                self.toggle_before_after_button.setChecked(False)
                self.toggle_before_after_button.setText("Before / After")
                self.toggle_before_after_button.blockSignals(False)
            if hasattr(self, "_act_toolbar_before_after"):
                self._act_toolbar_before_after.blockSignals(True)
                self._act_toolbar_before_after.setChecked(False)
                self._act_toolbar_before_after.blockSignals(False)

        idx = self.preview_mode_combo.findData(mode_val)
        if idx >= 0:
            self.preview_mode_combo.setCurrentIndex(idx)
        else:
            self._sync_preview_layer_button_label()

    def _on_toolbar_before_after_triggered(self, checked: bool) -> None:
        """Menghubungkan aksi Before/After pada Viewer Toolbar dengan kontrol pratinjau."""
        if hasattr(self, "toggle_before_after_button"):
            self.toggle_before_after_button.blockSignals(True)
            self.toggle_before_after_button.setChecked(checked)
            self.toggle_before_after_button.blockSignals(False)
        self._on_toggle_before_after_clicked(checked)
        self._sync_preview_layer_button_label()

    def _sync_preview_layer_button_label(self) -> None:
        """Memperbarui label aktif & centang menu pada Preview Layer dropdown di Viewer Toolbar."""
        if not hasattr(self, "preview_layer_button"):
            return
        short_labels = {
            PreviewMode.FINAL_DISPLAY.value: "Final Display",
            PreviewMode.ENHANCED.value: "Enhanced",
            PreviewMode.BACKGROUND_CORRECTED.value: "Linear",
            PreviewMode.BACKGROUND_MODEL.value: "BG Model",
            PreviewMode.ORIGINAL.value: "Original",
        }
        if self._is_showing_before:
            self.preview_layer_button.setText("Before (Original)")
        else:
            self.preview_layer_button.setText(short_labels.get(self._preview_mode.value, "Final Display"))
        if hasattr(self, "_preview_layer_actions"):
            for m_val, act in self._preview_layer_actions.items():
                act.blockSignals(True)
                act.setChecked((not self._is_showing_before) and (m_val == self._preview_mode.value))
                act.blockSignals(False)
        if hasattr(self, "_act_toolbar_before_after"):
            self._act_toolbar_before_after.blockSignals(True)
            self._act_toolbar_before_after.setChecked(bool(self._is_showing_before))
            self._act_toolbar_before_after.blockSignals(False)

    def _on_preview_mode_changed(self, _index: int) -> None:
        mode_val = self.preview_mode_combo.currentData()
        for m in PreviewMode:
            if m.value == mode_val:
                self._preview_mode = m
                break
        self._sync_preview_layer_button_label()
        self._update_displayed_preview()
        self._update_processing_accordion_summary()
        if self.viewer.has_image():
            self.log_manager.timeline_tracker.record_user_action(
                "PREVIEW_MODE_CHANGED",
                module="DISPLAY",
                details={"preview_mode": self._preview_mode.value},
            )
            self.log_manager.timeline_tracker.record_display_generation_details(
                display_mode=self._preview_mode.value,
            )
            self.log_manager.info(
                LogModule.DISPLAY,
                f"Preview mode: {self._preview_mode.value}.",
                details={"preview_mode": self._preview_mode.value},
            )
            self.log_manager.success(LogModule.DISPLAY, "Preview updated.")

    def _on_toggle_before_after_clicked(self, checked: bool) -> None:
        self._is_showing_before = checked
        btn_txt = "Sedang Menampilkan: SEBELUM Proses" if checked else "Before / After"
        self.toggle_before_after_button.setText(btn_txt)
        self._update_displayed_preview()
        if self.viewer.has_image():
            view_state = "BEFORE (Original)" if checked else f"AFTER ({self._preview_mode.value})"
            self.log_manager.timeline_tracker.record_user_action(
                "BEFORE_AFTER_ENABLED",
                module="DISPLAY",
                details={"before_after": "BEFORE" if checked else "AFTER", "active_mode": self._preview_mode.value},
            )
            self.log_manager.info(
                LogModule.DISPLAY,
                f"Before/After selection: {view_state}.",
                details={"before_after": "BEFORE" if checked else "AFTER", "active_mode": self._preview_mode.value},
            )

    def _update_displayed_preview(self) -> None:
        if not self.viewer.has_image():
            return

        target_mode = PreviewMode.ORIGINAL if self._is_showing_before else self._preview_mode
        img = self._get_or_compute_preview_for_mode(target_mode)

        if img is not None and not img.isNull():
            sci_target = (
                self._last_pipeline_result.linear_result
                if self._last_pipeline_result is not None and self._last_pipeline_result.linear_result is not None
                else self._get_current_active_scientific_data()
            )
            self.viewer.set_image(img, sci_target, preserve_view=True)
            self._sync_ahd_for_current_view()
            if hasattr(self, "image_action_toolbar"):
                self._refresh_image_toolbar_state()
            if hasattr(self, "status_view_info"):
                mode_str = "Sebelum Pemrosesan (Original)" if self._is_showing_before else self._preview_mode.value
                self.status_view_info.setText(f"Pratinjau: {mode_str}")
            if self._is_showing_before:
                self.statusBar().showMessage("Menampilkan Pratinjau: Original (Sebelum Pemrosesan)")
            else:
                self.statusBar().showMessage(f"Menampilkan Pratinjau: {self._preview_mode.value}")

    def _on_processing_state_changed(self, state: ProcessingState) -> None:
        """Menangani sinkronisasi status UI berdasarkan status pemrosesan aktif."""
        is_busy = self.state_manager.is_busy
        self._set_input_controls_enabled(not is_busy)

    def _set_input_controls_enabled(self, enabled: bool) -> None:
        """Mengaktifkan/menonaktifkan tombol navigasi & pembuka berkas selama pemrosesan berjalan."""
        self.open_button.setEnabled(enabled)
        self.open_multi_button.setEnabled(enabled)
        self.open_folder_button.setEnabled(enabled)
        self.open_video_button.setEnabled(enabled)
        self.open_ser_button.setEnabled(enabled)
        has_any_image = self.sequence_manager.frame_count > 0 or self.viewer.has_image()
        self.close_button.setEnabled(enabled and has_any_image)
        self.profile_combo.setEnabled(False)  # Selalu terkunci pada Basic sebagai satu-satunya profil
        self.adv_settings_toggle.setEnabled(enabled)
        self.adv_bg_method_combo.setEnabled(enabled)
        self.adv_clahe_enable_checkbox.setEnabled(enabled)
        self.adv_clahe_clip_combo.setEnabled(enabled)
        self.adv_stretch_combo.setEnabled(enabled)
        self.flat_checkbox.setEnabled(enabled)
        flat_checked = self.flat_checkbox.isChecked()
        has_flat = self._loaded_master_flat is not None
        self.flat_input_type_combo.setEnabled(enabled and flat_checked)
        self.select_flat_button.setEnabled(enabled and flat_checked)
        self.preview_flat_button.setEnabled(enabled and flat_checked and has_flat)
        self.clear_flat_button.setEnabled(enabled and flat_checked and has_flat)
        if hasattr(self, "roi_select_button"):
            self.roi_select_button.setEnabled(enabled and has_any_image)
        if hasattr(self, "roi_clear_button"):
            self.roi_clear_button.setEnabled(enabled and self._current_protected_roi is not None)
        if enabled:
            self._refresh_sequence_controls()
        else:
            self.frame_combo.setEnabled(False)
            self.prev_frame_button.setEnabled(False)
            self.next_frame_button.setEnabled(False)
        if hasattr(self, "image_action_toolbar"):
            self._refresh_image_toolbar_state()

    def _refresh_processing_controls(self, *, preserve_status_label: bool = False) -> None:
        """Memperbarui informasi pra-pemrosesan dan status tombol 'Mulai Pemrosesan Otomatis'."""
        from hilalone.processing.profile_manager import get_unified_profile_config

        prof_enum = self.selected_processing_profile()
        u_cfg = get_unified_profile_config(prof_enum)
        self.profile_summary_label.setText(
            f"{u_cfg.short_summary_id}\n"
            f"Karakteristik: {u_cfg.characteristics_id}\n"
            f"Risiko: {u_cfg.risk_note_id}"
        )

        stk_cfg = u_cfg.stacking_config
        method_txt = f"{stk_cfg.profile.value} — {stk_cfg.description_id}"
        self._set_row("proc_method", method_txt, visible=True)

        flat_compat = self._evaluate_current_flat_compatibility()
        self._update_flat_details_section(flat_compat)

        flat_checked = self.flat_checkbox.isChecked()
        has_flat = self._loaded_master_flat is not None
        if flat_checked:
            if not has_flat:
                flat_txt = "Aktif — Master Flat belum dipilih (belum diterapkan)"
            else:
                flat_txt = f"Siap diterapkan ({self._loaded_master_flat.source_description})"
        else:
            flat_txt = "Nonaktif (Opsional)"
        self._set_row("proc_flat_status", flat_txt, visible=True)

        mode = self.sequence_manager.input_mode
        total = self.sequence_manager.frame_count
        rep = self.sequence_manager.compatibility_report

        is_running = self._is_stacking_running() or self._is_pipeline_running()
        self.cancel_stacking_button.setEnabled(self._is_stacking_running())
        self.cancel_pipeline_button.setEnabled(self._is_pipeline_running())
        self.start_calibration_button.setEnabled(
            not is_running and flat_checked and has_flat and total > 0
        )

        has_any_image = total > 0 or self.viewer.has_image()
        if hasattr(self, "roi_select_button"):
            self.roi_select_button.setEnabled(has_any_image and not is_running)
        if hasattr(self, "roi_clear_button"):
            self.roi_clear_button.setEnabled(self._current_protected_roi is not None and not is_running)

        flat_ready_to_click = (not flat_checked) or has_flat

        if total == 0:
            self._set_row("proc_total_frames", "0 frame", visible=True)
            self._set_row("proc_compatible_frames", "0", visible=True)
            self._set_row("proc_incompatible_frames", "0", visible=True)
            self._set_row("proc_error_frames", "0", visible=True)
            self.start_stacking_button.setEnabled(False)
            self.start_auto_process_button.setEnabled(False)
            if not is_running and not preserve_status_label:
                self.stacking_progress_bar.setVisible(False)
                self.stacking_progress_bar.setValue(0)
                self.stacking_status_label.setText(
                    "Belum ada gambar dibuka. Buka Single Image, Multiple Images, Video, atau SER."
                )
            self._update_result_section()
            if hasattr(self, "image_action_toolbar"):
                self._refresh_image_toolbar_state()
            self._update_processing_accordion_summary()
            return

        if mode == InputMode.SINGLE:
            self._set_row("proc_total_frames", "1 frame (Single Image)", visible=True)
            self._set_row("proc_compatible_frames", "1", visible=True)
            self._set_row("proc_incompatible_frames", "0", visible=True)
            self._set_row("proc_error_frames", "0", visible=True)
            self.start_stacking_button.setEnabled(False)

            can_auto = not is_running and flat_ready_to_click
            self.start_auto_process_button.setEnabled(can_auto)

            if not is_running and self._last_pipeline_result is None and not preserve_status_label:
                if flat_checked and not has_flat:
                    self.stacking_status_label.setText(
                        "Kalibrasi Flat aktif: Silakan pilih Master Flat terlebih dahulu (tombol Mulai dinonaktifkan)."
                    )
                else:
                    self.stacking_status_label.setText("Mode Single Image siap untuk pemrosesan otomatis (Stacking dilewati).")
            self._update_result_section()
            if hasattr(self, "image_action_toolbar"):
                self._refresh_image_toolbar_state()
            self._update_processing_accordion_summary()
            return

        # Mode MULTI, VIDEO, atau SER (stacking wajib)
        self._set_row("proc_total_frames", f"{rep.total_files} frame", visible=True)
        self._set_row("proc_compatible_frames", str(rep.compatible_count), visible=True)
        self._set_row("proc_incompatible_frames", str(rep.incompatible_count), visible=True)
        self._set_row("proc_error_frames", str(rep.error_count), visible=True)

        can_stack = (
            not is_running
            and self.sequence_manager.stacking_required
            and rep.compatible_count >= 2
            and flat_ready_to_click
        )
        self.start_stacking_button.setEnabled(can_stack)

        can_auto = (
            not is_running
            and rep.compatible_count >= 2
            and flat_ready_to_click
        )
        self.start_auto_process_button.setEnabled(can_auto)

        if not is_running and self._last_pipeline_result is None and self._last_stacking_result is None and not preserve_status_label:
            if rep.compatible_count < 2:
                self.stacking_status_label.setText(
                    f"Tidak dapat memproses: hanya {rep.compatible_count} frame kompatibel (minimal 2 frame diperlukan)."
                )
            elif flat_checked and not has_flat:
                self.stacking_status_label.setText(
                    "Kalibrasi Flat aktif: Silakan pilih berkas/sequence Master Flat terlebih dahulu."
                )
            elif rep.incompatible_count > 0 or rep.error_count > 0:
                self.stacking_status_label.setText(
                    f"Perhatian: Terdapat {rep.incompatible_count} frame inkompatibel dan "
                    f"{rep.error_count} frame error. Konfirmasi diperlukan sebelum pemrosesan."
                )
            else:
                self.stacking_status_label.setText(
                    f"Siap menjalankan pemrosesan otomatis ({rep.compatible_count} frame kompatibel)."
                )

        self._update_result_section()
        if hasattr(self, "image_action_toolbar"):
            self._refresh_image_toolbar_state()
        self._update_processing_accordion_summary()

    def _update_result_section(self) -> None:
        """Menampilkan atau menyembunyikan rincian hasil stacking dan pipeline terakhir."""
        pipe_res = self._last_pipeline_result
        stk_res = self._last_stacking_result

        if pipe_res is None and stk_res is None:
            self.stacking_result_container.setVisible(False)
            self.preview_controls_box.setVisible(True)
            self.histogram_container.setVisible(False)
            if hasattr(self, "acc_nested_results"):
                self.acc_nested_results.set_summary("Belum diproses")
            if hasattr(self, "acc_nested_histogram"):
                self.acc_nested_histogram.set_summary("Belum ada grafik")
            self.save_result_button.setEnabled(False)
            self.save_linear_fits_button.setEnabled(False)
            self.save_linear_tiff_button.setEnabled(False)
            self.save_enhanced_fits_button.setEnabled(False)
            self.export_display_png_button.setEnabled(False)
            for k, _ in _PROC_RESULT_ROWS:
                self._set_row(k, EMPTY_VALUE, visible=False)
            for k, _ in _PROC_PIPELINE_ROWS:
                self._set_row(k, EMPTY_VALUE, visible=False)
            return

        if pipe_res is not None:
            import numpy as np

            # Tampilkan hasil pipeline lengkap
            arr = pipe_res.linear_result
            finite_mask = np.isfinite(arr)
            min_v = float(np.min(arr[finite_mask])) if np.any(finite_mask) else 0.0
            max_v = float(np.max(arr[finite_mask])) if np.any(finite_mask) else 0.0
            range_str = f"[{min_v:.4g}, {max_v:.4g}]"

            frames_used_txt = (
                f"{pipe_res.stacking_result.stacked_frame_count} frame digabungkan"
                if pipe_res.stacking_result
                else "1 frame (Single Image — stacking dilewati)"
            )

            bg_info = (
                f"{pipe_res.background_result.effective_method.value} "
                f"({pipe_res.background_result.accepted_sample_count} sampel diterima, "
                f"{pipe_res.background_result.protected_pixel_count} px dilindungi)"
            )
            enh_info = (
                f"CLAHE aktif (clip={pipe_res.enhancement_result.effective_clip_limit:.4f}, "
                f"noise_amp={pipe_res.enhancement_result.noise_amplification_ratio:.2f}×)"
                if pipe_res.enhancement_result.config_used.enabled
                else "CLAHE nonaktif"
            )
            hist_info = (
                f"{pipe_res.histogram_result.effective_method.value} "
                f"(vmin={pipe_res.histogram_result.vmin:.3g}, vmax={pipe_res.histogram_result.vmax:.3g})"
            )

            self._set_row("res_status", f"Selesai (Pipeline Otomatis Profil {pipe_res.profile.value})", visible=True)
            self._set_row("res_frames_used", frames_used_txt, visible=True)
            self._set_row("res_algorithm", f"Pipeline Terpadu ({pipe_res.profile.value})", visible=True)
            self._set_row("res_dtype_range", f"float32 linear | shape {arr.shape} | rentang {range_str}", visible=True)
            self._set_row("res_rejected_samples", f"{pipe_res.background_result.rejected_sample_count} sampel background ditolak", visible=True)

            self._set_row("pipe_stage", "Tahap 6/6 (Histogram Transformation)", visible=True)
            self._set_row("pipe_profile", pipe_res.profile.value, visible=True)
            self._set_row("pipe_bg_summary", bg_info, visible=True)
            self._set_row("pipe_enh_summary", enh_info, visible=True)
            self._set_row("pipe_hist_summary", hist_info, visible=True)
            self._set_row("pipe_gradient_reduc", f"{pipe_res.background_result.residual_stats.gradient_reduction_ratio:.1%}", visible=True)
            over_txt = (
                f"Peringatan ({pipe_res.background_result.residual_stats.overcorrection_score:.2f})"
                if pipe_res.background_result.residual_stats.overcorrection_warning
                else f"Aman ({pipe_res.background_result.residual_stats.overcorrection_score:.2f})"
            )
            self._set_row("pipe_overcorrection", over_txt, visible=True)

            hist_lines = [
                f"Mode: {pipe_res.input_mode}",
                f"Profil: {pipe_res.profile.value}",
                f"Background: {pipe_res.background_result.effective_method.value}",
                f"Enhancement: {enh_info}",
                f"Display: {hist_info}",
            ]
            if pipe_res.flat_report and pipe_res.flat_report.applied:
                hist_lines.append(f"Flat-field: DITERAPKAN ({pipe_res.flat_report.source_description})")
            else:
                hist_lines.append("Flat-field: Tidak diterapkan")
            self._set_row("res_history", "\n".join(hist_lines), visible=True)

            # Tampilkan grafik histogram
            chart_qimg = pipe_res.histogram_result.histogram_chart_preview
            if chart_qimg is not None and not chart_qimg.isNull():
                self.histogram_chart_label.setPixmap(QPixmap.fromImage(chart_qimg))
                self.histogram_container.setVisible(True)

            self.preview_controls_box.setVisible(True)
            self.stacking_result_container.setVisible(True)
            if hasattr(self, "acc_nested_results"):
                self.acc_nested_results.set_summary(f"Selesai ({pipe_res.profile.value})")
                self.acc_nested_results.set_expanded(True)
            if hasattr(self, "acc_nested_histogram"):
                self.acc_nested_histogram.set_summary("Grafik Terkini")
            is_running = self._is_stacking_running() or self._is_pipeline_running()
            self.save_linear_fits_button.setEnabled(not is_running)
            self.save_linear_tiff_button.setEnabled(not is_running)
            self.save_enhanced_fits_button.setEnabled(not is_running)
            self.export_display_png_button.setEnabled(not is_running)
            self.save_result_button.setEnabled(not is_running)
            return

        # Hanya Stacking Result (jika dijalankan lewat Mulai Stacking)
        res = stk_res
        assert res is not None
        import numpy as np

        arr = res.stacked_scientific_data
        finite_mask = np.isfinite(arr)
        min_v = float(np.min(arr[finite_mask])) if np.any(finite_mask) else 0.0
        max_v = float(np.max(arr[finite_mask])) if np.any(finite_mask) else 0.0
        range_str = f"[{min_v:.4g}, {max_v:.4g}]"

        excl_count = len(res.excluded_frames)
        prof_str = res.profile_config.profile.value
        algo_str = res.effective_algorithm.value
        dtype_str = str(arr.dtype)
        flat_applied = bool(res.flat_report and res.flat_report.applied)

        self._set_row("res_status", "Selesai (Data ilmiah linear float32 dipertahankan)", visible=True)
        self._set_row("res_frames_used", f"{res.stacked_frame_count} digunakan / {res.total_input_frames} total ({excl_count} dikecualikan)", visible=True)
        self._set_row("res_algorithm", f"{prof_str} ({algo_str})", visible=True)
        self._set_row("res_dtype_range", f"{dtype_str} | shape {arr.shape} | rentang {range_str}", visible=True)
        self._set_row("res_rejected_samples", f"{res.total_rejected_pixel_samples} sampel piksel outlier ditolak", visible=True)

        for k, _ in _PROC_PIPELINE_ROWS:
            self._set_row(k, EMPTY_VALUE, visible=False)

        hist_lines = [
            f"Mode input: {self.sequence_manager.input_mode.value}",
            f"Profil: {prof_str} ({algo_str})",
        ]
        if flat_applied and res.flat_report is not None:
            fr = res.flat_report
            hist_lines.extend(
                [
                    f"Flat-field: DITERAPKAN ({fr.source_description})",
                    f"Format & Dimensi Flat: {fr.flat_format} | {fr.width}×{fr.height} px ({fr.channels} kanal)",
                    f"Normalisasi Flat: {fr.normalization_method} (median awal={fr.flat_median_before_norm:.4g})",
                    f"Invalid Pixels Flat: {fr.invalid_pixel_count} piksel",
                ]
            )
        else:
            reason_not_applied = (
                res.flat_report.not_applied_reason
                if (res.flat_report is not None and res.flat_report.not_applied_reason)
                else "Opsi Apply Flat Calibration tidak diaktifkan oleh pengguna"
            )
            hist_lines.append(f"Flat-field: TIDAK DITERAPKAN ({reason_not_applied})")

        hist_lines.append("Registrasi/Alignment: TIDAK ADA (dilarang pada MVP 1.0)")
        if res.excluded_frames:
            excl_preview = ", ".join(f"#{ef.frame_index + 1} ({ef.file_name})" for ef in res.excluded_frames[:4])
            if len(res.excluded_frames) > 4:
                excl_preview += f", +{len(res.excluded_frames) - 4} lainnya"
            hist_lines.append(f"Frame dikecualikan: {excl_preview}")
        if res.warnings:
            hist_lines.append(f"Peringatan tercatat: {len(res.warnings)} item")

        self._set_row("res_history", "\n".join(hist_lines), visible=True)
        self.stacking_result_container.setVisible(True)
        if hasattr(self, "acc_nested_results"):
            self.acc_nested_results.set_summary(f"Selesai ({res.stacked_frame_count} Frame)")
            self.acc_nested_results.set_expanded(True)
        self.preview_controls_box.setVisible(True)
        self.histogram_container.setVisible(False)
        is_running = self._is_stacking_running() or self._is_pipeline_running()
        self.save_result_button.setEnabled(not is_running)
        self.save_linear_fits_button.setEnabled(not is_running)
        self.save_linear_tiff_button.setEnabled(not is_running)
        self.save_enhanced_fits_button.setEnabled(False)
        self.export_display_png_button.setEnabled(not is_running)

    def _confirm_exclude_invalid_frames(self, validation: PreStackValidationReport) -> bool:
        """Meminta konfirmasi pengguna bila sequence memiliki frame inkompatibel/error.

        Menampilkan daftar jelas frame mana yang akan diproses dan frame mana yang
        dikecualikan beserta alasannya, sehingga tidak ada frame yang dibuang diam-diam.
        """
        used_list = ", ".join(f"#{idx + 1}" for idx in validation.included_frame_indices[:12])
        if len(validation.included_frame_indices) > 12:
            used_list += f", ... (total {len(validation.included_frame_indices)} frame)"

        excl_lines = [
            f"• Frame #{ef.frame_index + 1} '{ef.file_name}': {ef.reason}"
            for ef in validation.excluded_frames[:8]
        ]
        if len(validation.excluded_frames) > 8:
            excl_lines.append(
                f"... dan {len(validation.excluded_frames) - 8} frame bermasalah lainnya."
            )
        excl_text = "\n".join(excl_lines)

        msg = (
            "Ditemukan frame yang TIDAK KOMPATIBEL atau ERROR di dalam sequence.\n"
            "HILALONE tidak pernah membuang frame secara diam-diam.\n\n"
            f"Frame yang AKAN DIPROSES ({len(validation.included_frame_indices)} frame):\n"
            f"{used_list}\n\n"
            f"Frame yang AKAN DIKECUALIKAN ({len(validation.excluded_frames)} frame):\n"
            f"{excl_text}\n\n"
            "Apakah Anda ingin melanjutkan stacking hanya dengan frame yang kompatibel "
            "(seluruh frame yang dikecualikan akan dicatat dalam laporan hasil)?"
        )
        ans = QMessageBox.question(
            self,
            "Konfirmasi Pengecualian Frame Bermasalah",
            msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return ans == QMessageBox.StandardButton.Yes

    def _confirm_shift_risk(self, _message: str) -> bool:
        """Pemeriksaan stabilitas posisi dinonaktifkan (MVP 1.0); selalu lanjutkan tanpa popup dialog."""
        return True

    def _on_start_stacking_clicked(self) -> None:
        self.start_stacking(wait_for_completion=False)

    def start_stacking(self, *, wait_for_completion: bool = False) -> bool:
        """Menjalankan alur validasi pra-stacking lalu memulai StackingWorker secara langsung."""
        if self._is_stacking_running():
            return False

        if self.sequence_manager.frame_count == 0 or not self.sequence_manager.stacking_required:
            self._show_error(
                "Stacking hanya dapat dijalankan pada mode Multiple Images, Video, atau SER."
            )
            return False

        if self.flat_checkbox.isChecked():
            if self._loaded_master_flat is None:
                self._show_error(
                    "Kalibrasi Flat diaktifkan, tetapi berkas/sequence Master Flat belum dipilih.\n"
                    "Silakan pilih Master Flat terlebih dahulu atau nonaktifkan opsi Apply Flat Calibration."
                )
                return False

        try:
            from hilalone.processing.stacking import validate_sequence_for_stacking

            validation = validate_sequence_for_stacking(
                self.sequence_manager.input_mode,
                self.sequence_manager.entries,
                allow_exclude_incompatible_and_error=True,
            )
        except StackingError as err:
            self._show_error(str(err))
            return False

        if len(validation.included_frame_indices) < 2:
            self._show_error(
                f"Jumlah frame yang kompatibel hanya {len(validation.included_frame_indices)} frame "
                "(minimal 2 frame diperlukan untuk menjalankan stacking)."
            )
            return False

        total_frames = self.sequence_manager.frame_count
        excluded_unselected: set[int] = set()
        if hasattr(self, "panel_b") and total_frames > 0:
            selected_set = set(self.panel_b.get_selected_frame_indices())
            excluded_unselected = set(range(total_frames)) - selected_set
            remaining_selected = total_frames - len(excluded_unselected)
            if remaining_selected < 2:
                self._show_error(
                    f"Hanya {remaining_selected} frame yang dicentang pada daftar frame. "
                    "Minimal 2 frame diperlukan untuk menjalankan stacking."
                )
                return False

        allow_exclude_invalid = False
        if len(validation.excluded_frames) > 0:
            if not self._confirm_exclude_invalid_frames(validation):
                self.stacking_status_label.setText(
                    "Stacking dibatalkan oleh pengguna pada tahap konfirmasi kompatibilitas frame."
                )
                return False
            allow_exclude_invalid = True

        self._last_allow_exclude_invalid = allow_exclude_invalid
        return self._launch_stacking_worker(
            excluded_frame_indices=excluded_unselected if excluded_unselected else None,
            allow_exclude_incompatible_and_error=allow_exclude_invalid,
            confirm_proceed_with_shift_risk=True,
            wait_for_completion=wait_for_completion,
        )

    def _launch_stacking_worker(
        self,
        *,
        excluded_frame_indices: set[int] | None = None,
        allow_exclude_incompatible_and_error: bool,
        confirm_proceed_with_shift_risk: bool = True,
        wait_for_completion: bool = False,
    ) -> bool:
        profile = self.selected_stacking_profile()
        master_flat = self._loaded_master_flat if self.flat_checkbox.isChecked() else None

        run_rec = self.log_manager.start_processing_run(
            input_summary={
                "mode": self.sequence_manager.input_mode.value,
                "total_frames": self.sequence_manager.frame_count,
            },
            processing_config={
                "profile": profile.value,
                "flat_enabled": bool(master_flat is not None),
            },
        )
        self._active_stacking_run_id = run_rec.run_id
        self.log_manager.section("IMAGE STACKING", module=LogModule.STACKING, run_id=run_rec.run_id)
        self.log_manager.info(
            LogModule.STACKING,
            f"Starting image integration | Profile: {profile.value}.",
            details={
                "run_id": run_rec.run_id,
                "profile": profile.value,
                "input_frames": self.sequence_manager.frame_count,
                "flat_enabled": bool(master_flat is not None),
            },
            run_id=run_rec.run_id,
        )

        from hilalone.gui.stacking_worker import StackingWorker

        worker = StackingWorker(
            self.sequence_manager,
            profile,
            master_flat=master_flat,
            excluded_frame_indices=excluded_frame_indices,
            allow_exclude_incompatible_and_error=allow_exclude_incompatible_and_error,
            check_position_stability=False,
            confirm_proceed_with_shift_risk=True,
            run_id=run_rec.run_id,
            log_manager=self.log_manager,
            parent=self,
        )
        self._cancel_requested_by_ui = False
        self._stacking_worker = worker
        worker.progress_updated.connect(self._on_stacking_progress)
        worker.stacking_finished.connect(self._on_stacking_finished)
        worker.stacking_cancelled.connect(self._on_stacking_cancelled)
        worker.confirmation_required.connect(self._on_stacking_confirmation_required)
        worker.stacking_failed.connect(self._on_stacking_failed)
        worker.finished.connect(lambda w=worker: self._on_worker_thread_finished(w))

        self._set_input_controls_enabled(False)
        self.state_manager.transition_to(ProcessingState.PROCESSING)
        self.start_stacking_button.setEnabled(False)
        self.cancel_stacking_button.setEnabled(True)
        self.save_result_button.setEnabled(False)
        self.stacking_progress_bar.setValue(0)
        self.stacking_progress_bar.setVisible(True)
        self.stacking_status_label.setText("Memulai proses stacking...")
        self.statusBar().showMessage(f"Menjalankan stacking ({profile.value})...")

        self._stacking_start_time = time.perf_counter()
        worker.start()

        if wait_for_completion:
            from PySide6.QtCore import QCoreApplication

            while self._stacking_worker is not None:
                self._stacking_worker.wait(10)
                QCoreApplication.processEvents()
            QCoreApplication.processEvents()
            return self._last_stacking_result is not None

        return True

    def cancel_stacking(self) -> None:
        """Meminta pembatalan proses stacking yang sedang berjalan di worker thread."""
        self._cancel_requested_by_ui = True
        self.state_manager.transition_to(ProcessingState.CANCELLING)
        self.cancel_stacking_button.setEnabled(False)
        self.stacking_status_label.setText("Membatalkan proses stacking secara aman...")
        self.log_manager.info(
            LogModule.SESSION,
            "Cancellation requested by user.",
            run_id=self._active_stacking_run_id,
        )
        if self._stacking_worker is not None:
            self._stacking_worker.request_cancel()

    def _on_stacking_progress(self, current_step: int, total_steps: int, message: str) -> None:
        if self._cancel_requested_by_ui:
            return
        total = max(1, int(total_steps))
        pct = int(round(100.0 * max(0, min(current_step, total)) / total))
        self.stacking_progress_bar.setVisible(True)
        self.stacking_progress_bar.setValue(pct)
        self.stacking_status_label.setText(message)
        self.statusBar().showMessage(f"Stacking [{pct}%]: {message}")

    def _on_stacking_finished(self, result_obj: object) -> None:
        try:
            if self._cancel_requested_by_ui:
                self._on_stacking_cancelled("Proses stacking dibatalkan oleh pengguna.")
                return
            if not isinstance(result_obj, StackingResult):
                self.state_manager.transition_to(ProcessingState.FAILED)
                return
            self._last_stacking_result = result_obj
            prof_str = result_obj.profile_config.profile.value
            algo_str = result_obj.effective_algorithm.value
            dtype_str = str(result_obj.stacked_scientific_data.dtype)
            out_h, out_w = result_obj.stacked_scientific_data.shape[:2]
            self.stacking_progress_bar.setVisible(True)
            self.stacking_progress_bar.setValue(100)
            self.stacking_status_label.setText(
                f"Stacking selesai: {result_obj.stacked_frame_count} frame digabungkan dengan "
                f"{prof_str} ({algo_str})."
            )
            dt_stack = time.perf_counter() - getattr(self, "_stacking_start_time", time.perf_counter())
            self.log_manager.success(
                LogModule.STACKING,
                "Image integration completed.",
                f"{result_obj.stacked_frame_count} frames integrated ({prof_str}, {algo_str}) | Output: {out_w}×{out_h} px {dtype_str} | {format_duration(duration_s=dt_stack)}",
                details={
                    "profile": prof_str,
                    "method": algo_str,
                    "frames_processed": result_obj.stacked_frame_count,
                    "frames_excluded": len(result_obj.excluded_frames),
                    "output_dtype": dtype_str,
                    "output_dimensions": f"{out_w}×{out_h} px",
                    "duration_ms": round(dt_stack * 1000.0, 3),
                },
                run_id=self._active_stacking_run_id,
            )
            self.log_manager.finish_processing_run("SUCCESS", run_id=self._active_stacking_run_id)
            if result_obj.preview is not None and not result_obj.preview.isNull():
                self.viewer.set_image(
                    result_obj.preview,
                    result_obj.stacked_scientific_data,
                    preserve_view=True,
                )
            self._ahd_stacking_rev_counter += 1
            self._ahd_view_d4 = (0, False)
            self._ahd_curves_active = False
            self._ahd_viewing_layer = "STACKED"
            self._sync_ahd_for_current_view()
            if hasattr(self, "status_view_info"):
                self.status_view_info.setText(f"Mode: Hasil Stacking ({prof_str})")
            if self.histogram_window is not None and self.histogram_window.isVisible():
                self.histogram_window.set_image_data(
                    result_obj.stacked_scientific_data,
                    f"{self._current_file_name or 'Citra'} (Hasil Stacking {prof_str})",
                )
            if hasattr(self, "image_action_toolbar"):
                self._refresh_image_toolbar_state()
            self.state_manager.transition_to(ProcessingState.COMPLETED)
            self.statusBar().showMessage(
                f"Hasil Stacking ({prof_str}): {result_obj.stacked_frame_count} frame  |  "
                f"dtype: {dtype_str}"
            )
        except Exception as exc:
            self.state_manager.transition_to(ProcessingState.FAILED)
            self.stacking_status_label.setText(f"Gagal menampilkan hasil: {exc}")
            self.log_manager.error(
                LogModule.STACKING,
                f"Failed to finalize stacking result: {exc}",
                exc=exc,
                run_id=self._active_stacking_run_id,
            )
            self.log_manager.finish_processing_run("FAILED", run_id=self._active_stacking_run_id)
            self._show_error(f"Gagal menampilkan hasil stacking: {exc}")
        finally:
            self._set_input_controls_enabled(True)
            self._refresh_processing_controls(preserve_status_label=self._cancel_requested_by_ui)

    def _on_stacking_cancelled(self, message: str) -> None:
        try:
            self._last_stacking_result = None
            self.state_manager.transition_to(ProcessingState.CANCELLED)
            self.stacking_progress_bar.setValue(0)
            self.stacking_progress_bar.setVisible(False)
            self.stacking_status_label.setText(f"Dibatalkan: {message}")
            self.log_manager.info(
                LogModule.STACKING,
                "Processing stopped safely.",
                run_id=self._active_stacking_run_id,
            )
            self.log_manager.cancelled(
                LogModule.SESSION,
                "Processing cancelled by user.",
                message,
                run_id=self._active_stacking_run_id,
            )
            self.log_manager.finish_processing_run("CANCELLED", run_id=self._active_stacking_run_id)
            self.statusBar().showMessage("Proses stacking dibatalkan oleh pengguna.")
        finally:
            self._set_input_controls_enabled(True)
            self._refresh_processing_controls(preserve_status_label=True)

    def _on_stacking_confirmation_required(self, message: str) -> None:
        self._set_input_controls_enabled(True)
        self.stacking_progress_bar.setValue(0)
        self.stacking_progress_bar.setVisible(False)
        if self._confirm_shift_risk(message):
            self._launch_stacking_worker(
                allow_exclude_incompatible_and_error=self._last_allow_exclude_invalid,
                confirm_proceed_with_shift_risk=True,
                wait_for_completion=False,
            )
        else:
            self.stacking_status_label.setText(
                "Stacking dibatalkan karena peringatan pergeseran posisi frame."
            )
            self._refresh_processing_controls(preserve_status_label=True)
            self.statusBar().showMessage("Stacking dibatalkan (pergeseran posisi > ambang).")

    def _on_stacking_failed(self, message: str) -> None:
        try:
            self._last_stacking_result = None
            self.state_manager.transition_to(ProcessingState.FAILED)
            self.stacking_progress_bar.setValue(0)
            self.stacking_progress_bar.setVisible(False)
            self.stacking_status_label.setText(f"Gagal: {message}")
            self.log_manager.error(
                LogModule.STACKING,
                "Image integration failed.",
                f"Reason: {message}",
                operation="stacking",
                run_id=self._active_stacking_run_id,
            )
            self.log_manager.finish_processing_run("FAILED", run_id=self._active_stacking_run_id)
            self.statusBar().showMessage("Proses stacking gagal.")
            self._show_error(message)
        finally:
            self._set_input_controls_enabled(True)
            self._refresh_processing_controls(preserve_status_label=True)

    def _on_worker_thread_finished(self, worker: StackingWorker) -> None:
        try:
            if self._stacking_worker is worker:
                self._stacking_worker = None
            worker.deleteLater()
            self.cancel_stacking_button.setEnabled(False)
            if self.state_manager.is_busy:
                self.state_manager.transition_to(
                    ProcessingState.COMPLETED if self._last_stacking_result is not None else ProcessingState.IDLE
                )
        finally:
            self._set_input_controls_enabled(True)
            self._refresh_processing_controls(preserve_status_label=True)

    # ------------------------------------------------- SAVE STACKING RESULT
    def save_stacking_result_dialog(self) -> Path | None:
        """Membuka dialog penyimpanan hasil stacking (.fits, .tif, atau .png)."""
        if self._last_stacking_result is None:
            self._show_error("Belum ada hasil stacking untuk disimpan.")
            return None

        prof_lower = self._last_stacking_result.profile_config.profile.value.lower()
        default_path = str(self.storage_manager.get_export_path(f"stacked_{prof_lower}", "fits"))
        file_filter = (
            "FITS Linear Float32 (*.fits *.fit);;"
            "TIFF Linear Float32 (*.tif *.tiff);;"
            "PNG Display Preview (*.png)"
        )
        out_path_str, _ = QFileDialog.getSaveFileName(
            self,
            "Simpan Hasil Stacking",
            default_path,
            file_filter,
        )
        if not out_path_str:
            return None
        return self.save_stacking_result_to_path(out_path_str)

    def save_stacking_result_to_path(self, output_path: str | Path) -> Path | None:
        """Menyimpan hasil stacking ke ``output_path`` tanpa menimpa berkas sumber."""
        t0 = time.perf_counter()
        if self._last_stacking_result is None:
            self._show_error("Belum ada hasil stacking untuk disimpan.")
            return None

        source_paths = [e.source_path for e in self.sequence_manager.entries]
        if self._master_flat_path is not None:
            source_paths.append(self._master_flat_path)
        if self._loaded_master_flat is not None:
            source_paths.extend(self._loaded_master_flat.source_paths)

        from hilalone.output_manager.stacking_writer import OutputWriteError, save_stacking_result

        try:
            saved_path, _json_path = save_stacking_result(
                self._last_stacking_result,
                output_path,
                source_paths=source_paths,
                write_json_report=True,
            )
        except OutputWriteError as err:
            self.log_manager.error(
                LogModule.OUTPUT,
                f"Failed to write stacking output to '{Path(output_path).name}'.",
                str(err),
                exc=err,
                operation="save_stacking_result",
            )
            self._show_error(str(err))
            return None

        self._last_dir = str(saved_path.parent)
        dt_save = time.perf_counter() - t0
        ext_low = saved_path.suffix.lower()
        if ext_low in (".fits", ".fit", ".fts"):
            prod_cat = "Scientific Master FITS (Stacked Linear)"
        elif ext_low in (".tif", ".tiff"):
            prod_cat = "Scientific TIFF Export (Stacked Linear)"
        else:
            prod_cat = "Display Preview PNG (Stacked)"
        log_output_saved(
            self.log_manager,
            saved_path,
            product_category=prod_cat,
            data_array=self._last_stacking_result.stacked_scientific_data,
            duration_ms=dt_save * 1000.0,
            json_report_path=_json_path,
        )
        self.stacking_status_label.setText(f"Hasil stacking disimpan ke: {saved_path.name}")
        self.statusBar().showMessage(f"Hasil stacking tersimpan: {saved_path}")
        return saved_path

    # ------------------------------------------------- AUTOMATED PROCESSING PIPELINE
    def _on_start_auto_process_clicked(self) -> None:
        self.start_automated_pipeline(wait_for_completion=False)

    def start_automated_pipeline(self, *, wait_for_completion: bool = False) -> bool:
        """Menjalankan full automated pipeline untuk Single Image atau Sequence."""
        if self._is_stacking_running() or self._is_pipeline_running():
            return False

        mode = self.sequence_manager.input_mode
        total = self.sequence_manager.frame_count

        if total == 0:
            self._show_error("Tidak ada gambar atau sequence yang dibuka untuk diproses.")
            return False

        if self.flat_checkbox.isChecked():
            if self._loaded_master_flat is None:
                self._show_error(
                    "Kalibrasi Flat diaktifkan, tetapi Master Flat belum dipilih.\n"
                    "Silakan pilih berkas Master Flat terlebih dahulu atau nonaktifkan opsi Apply Flat Calibration."
                )
                return False

        allow_exclude_invalid = False
        excluded_unselected: set[int] = set()
        if mode in (InputMode.MULTI, InputMode.VIDEO, InputMode.SER):
            if hasattr(self, "panel_b") and total > 0:
                selected_set = set(self.panel_b.get_selected_frame_indices())
                excluded_unselected = set(range(total)) - selected_set
                remaining_selected = total - len(excluded_unselected)
                if remaining_selected < 2:
                    self._show_error(
                        f"Hanya {remaining_selected} frame yang dicentang pada daftar frame. "
                        "Minimal 2 frame diperlukan untuk pemrosesan sequence."
                    )
                    return False

            rep = self.sequence_manager.compatibility_report
            if rep.compatible_count < 2:
                self._show_error(
                    f"Jumlah frame kompatibel hanya {rep.compatible_count} frame (minimal 2 frame diperlukan)."
                )
                return False
            if rep.incompatible_count > 0 or rep.error_count > 0:
                from hilalone.processing.stacking import validate_sequence_for_stacking

                val = validate_sequence_for_stacking(
                    mode,
                    self.sequence_manager.entries,
                    allow_exclude_incompatible_and_error=True,
                )
                if not self._confirm_exclude_invalid_frames(val):
                    self.stacking_status_label.setText("Pemrosesan dibatalkan pada konfirmasi frame bermasalah.")
                    return False
                allow_exclude_invalid = True

        base_prof = self.selected_processing_profile()
        bg_m = self.adv_bg_method_combo.currentData()
        clahe_on = self.adv_clahe_enable_checkbox.isChecked()
        clahe_c = float(self.adv_clahe_clip_combo.currentData() or 0.012)
        str_m = self.adv_stretch_combo.currentData()
        prot_rois = (self._current_protected_roi,) if self._current_protected_roi is not None else ()

        from hilalone.processing.profile_manager import customize_profile_config

        conf = customize_profile_config(
            base_prof,
            background_method=bg_m,
            protected_regions=prot_rois,
            clahe_enabled=clahe_on,
            clahe_clip_limit=clahe_c,
            stretch_method=str_m,
        )

        master_flat = self._loaded_master_flat if self.flat_checkbox.isChecked() else None

        run_rec = self.log_manager.start_processing_run(
            input_summary={
                "mode": mode.value,
                "total_frames": total,
                "excluded_by_user": len(excluded_unselected),
            },
            processing_config={
                "profile": conf.profile.value,
                "flat_enabled": bool(master_flat is not None),
                "background_method": conf.background_config.method.value,
                "clahe_enabled": conf.enhancement_config.enabled,
                "clahe_clip_limit": conf.enhancement_config.clip_limit,
                "stretch_method": conf.histogram_config.method.value,
            },
        )
        self._active_pipeline_run_id = run_rec.run_id
        self._active_pipeline_user_excluded = len(excluded_unselected)

        self.log_manager.timeline_tracker.update_user_configuration(
            {
                "profile": conf.profile.value,
                "flat_enabled": bool(master_flat is not None),
                "background_method": conf.background_config.method.value,
                "clahe_enabled": conf.enhancement_config.enabled,
                "clahe_clip_limit": conf.enhancement_config.clip_limit,
                "stretch_method": conf.histogram_config.method.value,
            }
        )
        self.log_manager.timeline_tracker.record_user_action(
            "START_AUTOMATIC_PROCESSING_CLICKED",
            module="SESSION",
            details={"run_id": run_rec.run_id, "profile": conf.profile.value},
            is_operation_trigger=True,
        )
        self.log_manager.timeline_tracker.record_operation_started(
            "AUTOMATED_PROCESSING_STARTED",
            module="SESSION",
            details={"run_id": run_rec.run_id, "profile": conf.profile.value},
        )

        self.log_manager.section("AUTOMATED PROCESSING PIPELINE", module=LogModule.SESSION, run_id=run_rec.run_id)
        self.log_manager.info(
            LogModule.SESSION,
            f"Starting automated processing | Run ID: {run_rec.run_id} | Profile: {conf.profile.value}.",
            details={
                "run_id": run_rec.run_id,
                "profile": conf.profile.value,
                "input_mode": mode.value,
                "input_frames": total,
                "flat_calibration": "ENABLED" if master_flat is not None else "DISABLED",
                "background_method": conf.background_config.method.value,
                "clahe_enabled": conf.enhancement_config.enabled,
                "stretch_method": conf.histogram_config.method.value,
            },
            run_id=run_rec.run_id,
        )

        from hilalone.gui.pipeline_worker import PipelineWorker

        worker = PipelineWorker(
            self.sequence_manager,
            config=conf,
            master_flat=master_flat,
            excluded_frame_indices=excluded_unselected if excluded_unselected else None,
            allow_exclude_incompatible_and_error=allow_exclude_invalid,
            confirm_proceed_with_shift_risk=True,
            run_id=run_rec.run_id,
            log_manager=self.log_manager,
            parent=self,
        )
        self._cancel_requested_by_ui = False
        self._pipeline_worker = worker

        worker.stage_changed.connect(self._on_pipeline_stage_changed)
        worker.progress_updated.connect(self._on_pipeline_progress)
        worker.pipeline_finished.connect(self._on_pipeline_finished)
        worker.pipeline_cancelled.connect(self._on_pipeline_cancelled)
        worker.pipeline_failed.connect(self._on_pipeline_failed)
        worker.confirmation_required.connect(self._on_pipeline_confirmation_required)
        worker.finished.connect(lambda w=worker: self._on_pipeline_worker_finished(w))

        self.state_manager.transition_to(ProcessingState.PROCESSING)
        self._set_input_controls_enabled(False)
        self.start_auto_process_button.setEnabled(False)
        self.start_stacking_button.setEnabled(False)
        self.cancel_pipeline_button.setEnabled(True)
        self.stacking_progress_bar.setValue(0)
        self.stacking_progress_bar.setVisible(True)
        self.stacking_status_label.setText("Memulai pemrosesan otomatis...")
        self.statusBar().showMessage(f"Menjalankan pemrosesan otomatis ({base_prof.value})...")

        self._pipeline_start_time = time.perf_counter()
        worker.start()

        if wait_for_completion:
            from PySide6.QtCore import QCoreApplication
            while self._pipeline_worker is not None:
                self._pipeline_worker.wait(10)
                QCoreApplication.processEvents()
            QCoreApplication.processEvents()
            return self._last_pipeline_result is not None

        return True

    def cancel_automated_pipeline(self) -> None:
        self._cancel_requested_by_ui = True
        self.state_manager.transition_to(ProcessingState.CANCELLING)
        self.cancel_pipeline_button.setEnabled(False)
        self.stacking_status_label.setText("Membatalkan pemrosesan otomatis secara aman...")
        self.log_manager.info(
            LogModule.SESSION,
            "Cancellation requested by user.",
            run_id=self._active_pipeline_run_id,
        )
        if self._pipeline_worker is not None:
            self._pipeline_worker.request_cancel()

    def _on_pipeline_stage_changed(self, stage_name: str, step: int, total_steps: int, msg: str) -> None:
        if self._cancel_requested_by_ui:
            return
        self.stacking_status_label.setText(f"[{stage_name}]: {msg}")
        self.statusBar().showMessage(f"Pipeline [{stage_name}]: {msg}")

    def _on_pipeline_progress(self, pct: int, msg: str) -> None:
        if self._cancel_requested_by_ui:
            return
        self.stacking_progress_bar.setVisible(True)
        self.stacking_progress_bar.setValue(pct)
        self.stacking_status_label.setText(msg)

    def _on_pipeline_finished(self, result_obj: object) -> None:
        try:
            if self._cancel_requested_by_ui:
                self._on_pipeline_cancelled("Pemrosesan otomatis dibatalkan oleh pengguna.")
                return
            if not isinstance(result_obj, PipelineResult):
                self.state_manager.transition_to(ProcessingState.FAILED)
                self._show_error("Hasil pemrosesan pipeline tidak valid.")
                return

            self._last_pipeline_result = result_obj
            if result_obj.stacking_result is not None:
                self._last_stacking_result = result_obj.stacking_result

            self.stacking_progress_bar.setVisible(True)
            self.stacking_progress_bar.setValue(100)
            self.stacking_status_label.setText(
                f"Pemrosesan otomatis selesai (Profil: {result_obj.profile.value})."
            )
            self._is_showing_before = False
            self.toggle_before_after_button.setChecked(False)
            self.toggle_before_after_button.setText("Before / After")
            self._preview_mode = PreviewMode.FINAL_DISPLAY
            self.preview_mode_combo.blockSignals(True)
            self.preview_mode_combo.setCurrentIndex(0)
            self.preview_mode_combo.blockSignals(False)

            # Langsung perbarui tampilan citra di layar dengan hasil akhir (FINAL_DISPLAY)
            self._ahd_pipeline_rev_counter += 1
            self._ahd_view_d4 = (0, False)
            self._ahd_curves_active = False
            self._ahd_viewing_layer = "PIPELINE"
            final_prev = result_obj.previews.get(PreviewMode.FINAL_DISPLAY)
            sci_target = (
                result_obj.linear_result
                if result_obj.linear_result is not None
                else result_obj.stacked_data
            )
            if final_prev is not None and not final_prev.isNull():
                self.viewer.set_image(final_prev, sci_target, preserve_view=True)
            self._update_displayed_preview()

            # Simpan backup citra sebelum proses untuk fitur Before / After
            orig_prev = result_obj.previews.get(PreviewMode.ORIGINAL)
            if orig_prev is not None and not orig_prev.isNull():
                self._original_unprocessed_qimage = orig_prev.copy()

            if hasattr(self, "status_view_info"):
                self.status_view_info.setText(f"Mode: Hasil Pemrosesan ({result_obj.profile.value})")

            if self.histogram_window is not None and self.histogram_window.isVisible():
                self.histogram_window.set_image_data(
                    sci_target,
                    f"{self._current_file_name or 'Citra'} (Hasil {result_obj.profile.value})",
                )

            wall_elapsed = time.perf_counter() - getattr(self, "_pipeline_start_time", time.perf_counter())
            elapsed_sec = getattr(result_obj, "total_elapsed_seconds", 0.0) or wall_elapsed
            run_id = self._active_pipeline_run_id or self.log_manager.current_run_id

            gen_files: list[str] = []
            export_rep = getattr(result_obj, "export_report", None)
            if export_rep is not None and hasattr(export_rep, "generated_files"):
                for out_f in export_rep.generated_files:
                    gen_files.append(str(out_f.path))
                    self.log_manager.info(
                        LogModule.OUTPUT,
                        f"File saved ({out_f.stage}): {out_f.path}",
                        run_id=run_id,
                    )

            log_pipeline_execution_details(
                self.log_manager,
                result_obj,
                run_id=run_id,
                total_input_frames=max(1, self.sequence_manager.frame_count),
                user_excluded_count=self._active_pipeline_user_excluded,
                curve_applied=self._curve_applied_in_session,
                output_files=tuple(gen_files),
                wall_elapsed_sec=elapsed_sec,
            )
            self.log_manager.success(
                LogModule.SESSION,
                "Automated processing completed successfully.",
                f"Run ID: {run_id} | Profile: {result_obj.profile.value} | {format_duration(duration_s=elapsed_sec)}",
                details={
                    "run_id": run_id,
                    "profile": result_obj.profile.value,
                    "duration_ms": round(elapsed_sec * 1000.0, 3),
                },
                run_id=run_id,
            )
            self.log_manager.finish_processing_run("SUCCESS", run_id=run_id, output_files=gen_files)

            if hasattr(self, "image_action_toolbar"):
                self._refresh_image_toolbar_state()

            self.state_manager.transition_to(ProcessingState.COMPLETED)
            self.statusBar().showMessage(f"Pemrosesan otomatis selesai ({result_obj.profile.value}).")
        except Exception as exc:
            self._last_pipeline_result = None
            self.state_manager.transition_to(ProcessingState.FAILED)
            self.stacking_status_label.setText(f"Gagal menampilkan hasil: {exc}")
            self.log_manager.error(
                LogModule.SESSION,
                f"Failed to finalize pipeline result: {exc}",
                exc=exc,
                run_id=self._active_pipeline_run_id,
            )
            self.log_manager.finish_processing_run("FAILED", run_id=self._active_pipeline_run_id)
            self._show_error(f"Gagal menampilkan hasil pemrosesan: {exc}")
        finally:
            self._set_input_controls_enabled(True)
            try:
                self._refresh_processing_controls(preserve_status_label=self._cancel_requested_by_ui)
            except Exception:
                pass

    def _on_pipeline_cancelled(self, message: str) -> None:
        try:
            self.state_manager.transition_to(ProcessingState.CANCELLED)
            self.stacking_progress_bar.setValue(0)
            self.stacking_progress_bar.setVisible(False)
            self.stacking_status_label.setText(f"Dibatalkan: {message}")
            run_id = self._active_pipeline_run_id or self.log_manager.current_run_id
            self.log_manager.info(
                LogModule.SESSION,
                "Processing stopped safely.",
                run_id=run_id,
            )
            self.log_manager.cancelled(
                LogModule.SESSION,
                "Processing cancelled by user.",
                message,
                run_id=run_id,
            )
            self.log_manager.finish_processing_run("CANCELLED", run_id=run_id)
            self.statusBar().showMessage("Pemrosesan otomatis dibatalkan.")
        finally:
            self._set_input_controls_enabled(True)
            self._refresh_processing_controls(preserve_status_label=True)

    def _on_pipeline_failed(self, message: str) -> None:
        try:
            self.state_manager.transition_to(ProcessingState.FAILED)
            self.stacking_progress_bar.setValue(0)
            self.stacking_progress_bar.setVisible(False)
            self.stacking_status_label.setText(f"Gagal: {message}")
            run_id = self._active_pipeline_run_id or self.log_manager.current_run_id
            self.log_manager.error(
                LogModule.SESSION,
                "Automated processing pipeline failed.",
                f"Reason: {message}",
                operation="automated_pipeline",
                run_id=run_id,
            )
            self.log_manager.finish_processing_run("FAILED", run_id=run_id)
            self.statusBar().showMessage("Pemrosesan otomatis gagal.")
            self._show_error(message)
        finally:
            self._set_input_controls_enabled(True)
            self._refresh_processing_controls(preserve_status_label=True)

    def _on_pipeline_confirmation_required(self, message: str) -> None:
        self._set_input_controls_enabled(True)
        self.stacking_progress_bar.setValue(0)
        self.stacking_progress_bar.setVisible(False)
        if self._confirm_shift_risk(message):
            self.start_automated_pipeline(wait_for_completion=False)
        else:
            self.stacking_status_label.setText("Pemrosesan dibatalkan karena peringatan pergeseran posisi frame.")
            self._refresh_processing_controls(preserve_status_label=True)

    def _on_pipeline_worker_finished(self, worker: PipelineWorker) -> None:
        try:
            if self._pipeline_worker is worker:
                self._pipeline_worker = None
            worker.deleteLater()
            self.cancel_pipeline_button.setEnabled(False)
            if self.state_manager.is_busy:
                self.state_manager.transition_to(
                    ProcessingState.COMPLETED if self._last_pipeline_result is not None else ProcessingState.IDLE
                )
        finally:
            self._set_input_controls_enabled(True)
            self._refresh_processing_controls(preserve_status_label=True)

    # ------------------------------------------------- SAVE PIPELINE RESULT
    def save_pipeline_result_dialog(self, target_type: str = "LINEAR_FITS") -> Path | None:
        """Membuka dialog penyimpanan produk hasil pemrosesan otomatis."""
        if self._last_pipeline_result is None and self._last_stacking_result is None:
            if not self.viewer.has_image():
                self._show_error("Belum ada hasil pemrosesan untuk disimpan.")
                return None
            if target_type == "DISPLAY_PNG":
                def_path = self.storage_manager.get_export_path("display", "png")
                out_path_str, _ = QFileDialog.getSaveFileName(
                    self,
                    "Ekspor Pratinjau Tampilan (PNG)",
                    str(def_path),
                    "PNG Display Preview (*.png)",
                )
                if not out_path_str:
                    return None
                pix = self.viewer.render_view_pixmap()
                pix.save(out_path_str, "PNG")
                self.statusBar().showMessage(f"Display saved · {out_path_str}")
                return Path(out_path_str)
            else:
                self._show_error(
                    "Hasil pemrosesan otomatis atau stacking belum dijalankan.\n"
                    "Jalankan Mulai Stacking atau Mulai Pemrosesan Otomatis terlebih dahulu "
                    "untuk menghasilkan berkas Master Ilmiah (FITS/TIFF)."
                )
                return None

        prof = self.selected_processing_profile().value.lower()
        if target_type == "LINEAR_FITS":
            def_path = self.storage_manager.get_export_path(f"processed_linear_{prof}", "fits")
            filt = "FITS Linear Float32 (*.fits *.fit)"
            save_kind = "LINEAR"
        elif target_type == "LINEAR_TIFF":
            def_path = self.storage_manager.get_export_path(f"processed_linear_{prof}", "tif")
            filt = "TIFF Linear Float32 (*.tif *.tiff)"
            save_kind = "LINEAR"
        elif target_type == "ENHANCED_FITS":
            def_path = self.storage_manager.get_export_path(f"processed_enhanced_{prof}", "fits")
            filt = "FITS Derived Enhanced Float32 (*.fits *.fit)"
            save_kind = "ENHANCED"
        elif target_type == "DISPLAY_PNG":
            def_path = self.storage_manager.get_export_path(f"processed_display_{prof}", "png")
            filt = "PNG Display Preview (*.png)"
            save_kind = "DISPLAY"
        else:
            def_path = self.storage_manager.get_export_path(f"processed_linear_{prof}", "fits")
            filt = "FITS (*.fits);;TIFF (*.tif);;PNG (*.png)"
            save_kind = "LINEAR"

        self.log_manager.timeline_tracker.begin_save_transaction(
            run_id=self._active_pipeline_run_id or self.log_manager.current_run_id,
            save_target=save_kind,
        )
        self.log_manager.timeline_tracker.mark_save_dialog_opened()
        out_path_str, _ = QFileDialog.getSaveFileName(
            self,
            "Simpan Hasil Pemrosesan Otomatis",
            str(def_path),
            filt,
        )
        if not out_path_str:
            self.log_manager.timeline_tracker.record_user_action(
                "FILE_DIALOG_CANCELLED",
                module="OUTPUT",
                action_result="CANCELLED",
            )
            self.log_manager.timeline_tracker.finalize_save_transaction()
            return None
        self.log_manager.timeline_tracker.mark_save_dialog_confirmed(out_path_str)
        return self.save_pipeline_result_to_path(out_path_str, save_target=save_kind)

    def save_pipeline_result_to_path(
        self,
        output_path: str | Path,
        save_target: str = "LINEAR",
    ) -> Path | None:
        """Menyimpan hasil pemrosesan otomatis ke disk dengan jaminan anti-overwrite."""
        t0 = time.perf_counter()
        if self._last_pipeline_result is None:
            if self._last_stacking_result is not None:
                return self.save_stacking_result_to_path(output_path)
            self._show_error("Belum ada hasil pemrosesan untuk disimpan.")
            return None

        if self.log_manager.timeline_tracker._active_save_tx is None:
            self.log_manager.timeline_tracker.begin_save_transaction(
                run_id=self._active_pipeline_run_id or self.log_manager.current_run_id,
                save_target=save_target,
            )

        source_paths: list[Path] = [e.source_path for e in self.sequence_manager.entries]
        if self._master_flat_path is not None:
            source_paths.append(self._master_flat_path)
        if self._loaded_master_flat is not None:
            source_paths.extend(self._loaded_master_flat.source_paths)

        from hilalone.output_manager.pipeline_writer import save_pipeline_result
        from hilalone.output_manager.stacking_writer import OutputWriteError

        try:
            saved_path, _json_path = save_pipeline_result(
                self._last_pipeline_result,
                output_path,
                save_target=save_target,
                source_paths=source_paths,
                write_json_report=True,
            )
        except OutputWriteError as err:
            self.log_manager.error(
                LogModule.OUTPUT,
                f"Failed to write output file '{Path(output_path).name}'.",
                str(err),
                exc=err,
                operation="save_pipeline_result",
            )
            self._show_error(str(err))
            return None

        dt_save = (time.perf_counter() - t0) * 1000.0
        ext_low = saved_path.suffix.lower()
        if save_target == "ENHANCED":
            prod_cat = "Derived Enhanced FITS/TIFF"
            arr_ref = self._last_pipeline_result.enhanced_result
        elif save_target == "DISPLAY" or ext_low == ".png":
            prod_cat = "Display Preview PNG"
            arr_ref = self._last_pipeline_result.display_result
        elif ext_low in (".tif", ".tiff"):
            prod_cat = "Scientific TIFF Export"
            arr_ref = self._last_pipeline_result.linear_result
        else:
            prod_cat = "Scientific Master FITS"
            arr_ref = self._last_pipeline_result.linear_result

        log_output_saved(
            self.log_manager,
            saved_path,
            product_category=prod_cat,
            data_array=arr_ref,
            duration_ms=dt_save,
            json_report_path=_json_path,
        )

        self._last_dir = str(saved_path.parent)
        self.stacking_status_label.setText(f"Hasil disimpan ke: {saved_path.name}")
        self.statusBar().showMessage(f"Hasil tersimpan: {saved_path}")
        return saved_path

    # ------------------------------------------------------------------ Help & Update Slots
    def _has_active_processing_worker(self) -> bool:
        """Memeriksa apakah ada pipeline atau stacking worker yang sedang berjalan."""
        return self._is_pipeline_running() or self._is_stacking_running()

    def _log_update_dialog_message(self, level: str, source: str, detail: str) -> None:
        """Meneruskan pesan status dari dialog updater ke LogManager."""
        lvl = (level or "INFO").upper()
        if lvl == "SUCCESS":
            self.log_manager.success("UPDATE", source, detail)
        elif lvl == "WARNING":
            self.log_manager.warning("UPDATE", source, detail)
        elif lvl == "ERROR":
            self.log_manager.error("UPDATE", source, detail)
        else:
            self.log_manager.info("UPDATE", source, detail)

    def open_report_issue_page(self, _checked: bool = False) -> None:
        """Membuka halaman GitHub Issues di browser default tanpa mengirim log otomatis."""
        opened = QDesktopServices.openUrl(QUrl(GITHUB_NEW_ISSUE_URL))
        self.log_manager.info(
            "HELP",
            "Report an Issue",
            f"Membuka formulir laporan masalah GitHub: {GITHUB_NEW_ISSUE_URL}",
        )
        if not opened:
            QMessageBox.information(
                self,
                "Report an Issue",
                f"Silakan buka halaman GitHub Issues melalui browser:\n\n{GITHUB_NEW_ISSUE_URL}",
            )

    def show_about_dialog(self, _checked: bool = False) -> None:
        """Menampilkan dialog khusus About HILALONE sesuai tema aktif."""
        if self.about_dialog is None:
            from hilalone.gui.about_dialog import AboutDialog

            self.about_dialog = AboutDialog(night_vision=self._is_night_vision, parent=self)
            self.about_dialog.check_updates_requested.connect(self.check_for_updates_interactive)
        else:
            self.about_dialog.apply_theme(self._is_night_vision)
        self.about_dialog.show()
        self.about_dialog.raise_()
        self.about_dialog.activateWindow()
        self.log_manager.info("HELP", "About HILALONE Dibuka", f"Versi aplikasi: v{__version__}")

    def _persist_update_preferences(self, config_path: Path | None = None) -> None:
        """Menyimpan preferensi & jadwal automatic update ke berkas konfigurasi bila aktif."""
        effective_cfg = config_path if config_path is not None else self._update_config_path
        if effective_cfg is None and not self._preferences_enabled():
            return
        try:
            save_update_preferences(self._update_prefs, effective_cfg)
        except Exception:
            pass

    def toggle_automatic_update_check(
        self,
        enabled: bool | None = None,
        *,
        config_path: Path | None = None,
    ) -> None:
        """Mengaktifkan atau menonaktifkan pemeriksaan pembaruan otomatis."""
        new_val = (
            not self._update_prefs.auto_update_check_enabled
            if enabled is None
            else bool(enabled)
        )
        self._update_prefs = replace(self._update_prefs, auto_update_check_enabled=new_val)
        if hasattr(self, "act_auto_update_check"):
            self.act_auto_update_check.blockSignals(True)
            self.act_auto_update_check.setChecked(new_val)
            self.act_auto_update_check.blockSignals(False)

        if not new_val:
            self._startup_update_timer.stop()
            self._reminder_update_timer.stop()

        self._persist_update_preferences(config_path)
        state_text = "diaktifkan" if new_val else "dinonaktifkan"
        self.log_manager.info(
            "UPDATE",
            "Automatic Update Check",
            f"Pemeriksaan pembaruan otomatis {state_text}.",
        )

    def _schedule_startup_update_check_if_eligible(self) -> None:
        """Menjadwalkan QTimer 10 detik setelah jendela utama ditampilkan bila memenuhi syarat."""
        if self._startup_timer_scheduled or self._is_closing or self._was_closed:
            return
        self._startup_timer_scheduled = True
        if not bool(self._is_frozen_checker()):
            return
        if not self._update_prefs.auto_update_check_enabled:
            return
        self._startup_update_timer.start(max(0, int(self._startup_update_delay_ms)))

    def paintEvent(self, event: Any) -> None:  # noqa: N802
        """Mencatat waktu first-paint jendela utama secara akurat untuk profiling startup."""
        super().paintEvent(event)
        if not self._first_paint_logged:
            self._first_paint_logged = True
            elapsed = time.perf_counter() - self._startup_t0
            logging.info("[STARTUP] First paint completed: %.3f s", elapsed)
            if self._is_dwm_cloaked:
                # Buka DWM cloak tepat setelah QBackingStore.flush() menyalin piksel gelap ke HWND
                QTimer.singleShot(0, lambda: self._set_windows_dwm_cloak(False))

    def showEvent(self, event: Any) -> None:  # noqa: N802
        """Menjadwalkan cek update otomatis sekitar 10 detik setelah tampilan siap."""
        super().showEvent(event)
        self._position_top_toolbar_separators()
        self._schedule_startup_update_check_if_eligible()

    def resizeEvent(self, event: Any) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._position_top_toolbar_separators()

    def _on_startup_update_timer_timeout(self) -> None:
        """Slot saat timer startup 10 detik berbunyi."""
        self.run_automatic_update_check()

    def _on_reminder_update_timer_timeout(self) -> None:
        """Slot saat pengingat 24 jam ('Later') berakhir."""
        self.run_automatic_update_check()

    def run_automatic_update_check(
        self,
        *,
        check_func: Any = None,
        now: datetime | None = None,
    ) -> bool:
        """Menjalankan pemeriksaan pembaruan otomatis di background bila syarat terpenuhi."""
        if self._is_closing or self._was_closed:
            return False
        if self._update_worker is not None and self._update_worker.isRunning():
            return False

        now_dt = now if now is not None else self._now_provider()
        is_frozen = bool(self._is_frozen_checker())
        if not should_run_automatic_check(self._update_prefs, now=now_dt, is_frozen=is_frozen):
            return False

        self._update_check_is_automatic = True
        chosen_check = check_func if check_func is not None else self._auto_check_func
        self.log_manager.info(
            "UPDATE",
            "Cek Pembaruan Otomatis",
            f"Memeriksa pembaruan rilis stabil di latar belakang (versi lokal: v{__version__})...",
        )
        from hilalone.updates.update_worker import UpdateWorker, UpdateWorkerMode

        worker = UpdateWorker(
            mode=UpdateWorkerMode.CHECK_ONLY,
            local_version=__version__,
            check_func=chosen_check,
            parent=self,
        )
        self._update_worker = worker
        worker.update_available.connect(self._on_update_available)
        worker.up_to_date.connect(self._on_update_up_to_date)
        worker.check_failed.connect(self._on_update_check_failed)
        worker.cancelled.connect(self._on_update_check_cancelled)
        worker.finished.connect(self._on_update_worker_finished)
        worker.start()
        return True

    def check_for_updates_interactive(
        self,
        _checked: bool = False,
        *,
        check_func: Any = None,
    ) -> None:
        """Memeriksa pembaruan GitHub Releases secara manual tanpa dibatasi jadwal 24 jam."""
        if self._update_worker is not None and self._update_worker.isRunning():
            if self._update_check_is_automatic:
                self._update_check_is_automatic = False
                if hasattr(self, "act_check_updates"):
                    self.act_check_updates.setEnabled(False)
                    self.act_check_updates.setText("Checking for Updates...")
                self.statusBar().showMessage("Memeriksa pembaruan HILALONE dari GitHub Releases...")
                return
            self.statusBar().showMessage("Pemeriksaan pembaruan sedang berjalan...", 3000)
            return

        self._update_check_is_automatic = False
        if hasattr(self, "act_check_updates"):
            self.act_check_updates.setEnabled(False)
            self.act_check_updates.setText("Checking for Updates...")
        self.statusBar().showMessage("Memeriksa pembaruan HILALONE dari GitHub Releases...")
        self.log_manager.info(
            "UPDATE",
            "Periksa Pembaruan",
            f"Memeriksa rilis stabil terbaru di GitHub Releases (versi saat ini: v{__version__})...",
        )

        from hilalone.updates.update_worker import UpdateWorker, UpdateWorkerMode

        worker = UpdateWorker(
            mode=UpdateWorkerMode.CHECK_ONLY,
            local_version=__version__,
            check_func=check_func,
            parent=self,
        )
        self._update_worker = worker
        worker.update_available.connect(self._on_update_available)
        worker.up_to_date.connect(self._on_update_up_to_date)
        worker.check_failed.connect(self._on_update_check_failed)
        worker.cancelled.connect(self._on_update_check_cancelled)
        worker.finished.connect(self._on_update_worker_finished)
        worker.start()

    def _restore_update_check_action(self) -> None:
        if hasattr(self, "act_check_updates"):
            self.act_check_updates.setEnabled(True)
            self.act_check_updates.setText("Check for Updates...")

    def _open_update_dialog(self, result: UpdateCheckResult) -> None:
        """Membuka UpdateDialog standar untuk mengunduh & memasang pembaruan."""
        if self._is_closing or self._was_closed:
            return
        if self.update_dialog is not None:
            self.update_dialog.cancel_active_download()
            self.update_dialog.close()
            self.update_dialog.deleteLater()
            self.update_dialog = None

        from hilalone.gui.update_dialog import UpdateDialog

        self.update_dialog = UpdateDialog(
            result,
            night_vision=self._is_night_vision,
            is_frozen=bool(self._is_frozen_checker()),
            active_processing_checker=self._has_active_processing_worker,
            parent=self,
        )
        self.update_dialog.log_message_requested.connect(self._log_update_dialog_message)
        self.update_dialog.install_close_requested.connect(self._close_for_installer_update)
        self.update_dialog.show()
        self.update_dialog.raise_()
        self.update_dialog.activateWindow()

    def _on_notification_update_now(self, result: UpdateCheckResult) -> None:
        """Handler saat pengguna memilih Update Now pada dialog notifikasi."""
        self.log_manager.info(
            "UPDATE",
            "Update Now Dipilih",
            f"Membuka dialog instalasi untuk {result.release.tag_name if result.release else 'rilis baru'}.",
        )
        self._open_update_dialog(result)

    def _on_notification_later(self, result: UpdateCheckResult) -> None:
        """Handler saat pengguna memilih Later: tunda 24 jam & jadwalkan pengingat ulang."""
        version_tag = (
            result.release.version.normalized
            if result.release is not None
            else result.local_version
        )
        now_dt = self._now_provider()
        self._update_prefs = snooze_update_reminder(
            self._update_prefs,
            version_tag,
            now=now_dt,
            reminder_interval=REMINDER_DELAY_INTERVAL,
        )
        self._persist_update_preferences()

        if (
            not self._is_closing
            and not self._was_closed
            and self._update_prefs.auto_update_check_enabled
            and bool(self._is_frozen_checker())
        ):
            delay_ms = max(1000, int(REMINDER_DELAY_INTERVAL.total_seconds() * 1000))
            self._reminder_update_timer.start(delay_ms)

        self.log_manager.info(
            "UPDATE",
            "Pembaruan Ditunda",
            f"Pengingat pembaruan v{version_tag} ditunda selama 24 jam.",
        )

    def _show_update_notification(self, result: UpdateCheckResult) -> None:
        """Menampilkan dialog notifikasi update tanpa menduplikasi versi yang sedang tampil."""
        if self._is_closing or self._was_closed or result.release is None:
            return
        candidate_ver = result.release.version.normalized

        existing_notif = getattr(self, "update_notification_dialog", None)
        if existing_notif is not None and existing_notif.isVisible():
            existing_rel = existing_notif.check_result.release
            if existing_rel is not None and existing_rel.version.normalized == candidate_ver:
                existing_notif.raise_()
                existing_notif.activateWindow()
                return
            existing_notif.blockSignals(True)
            existing_notif.close()
            existing_notif.deleteLater()
            self.update_notification_dialog = None

        existing_upd = getattr(self, "update_dialog", None)
        if existing_upd is not None and existing_upd.isVisible():
            return

        self._update_prefs = record_notification_shown(self._update_prefs, candidate_ver)
        self._persist_update_preferences()

        from hilalone.gui.update_notification_dialog import UpdateNotificationDialog

        notif = UpdateNotificationDialog(
            result,
            night_vision=self._is_night_vision,
            parent=self,
        )
        notif.update_now_requested.connect(self._on_notification_update_now)
        notif.later_requested.connect(self._on_notification_later)
        self.update_notification_dialog = notif
        notif.show()
        notif.raise_()
        notif.activateWindow()

    def _on_update_available(self, result: UpdateCheckResult) -> None:
        if self._is_closing or self._was_closed:
            return

        was_automatic = self._update_check_is_automatic
        if was_automatic:
            now_dt = self._now_provider()
            self._update_prefs = record_check_timestamp(self._update_prefs, now=now_dt)
            self._persist_update_preferences()
            if result.release is None:
                return
            if not should_show_update_notification(
                self._update_prefs,
                result.release.tag_name,
                local_version=__version__,
                draft=result.release.draft,
                prerelease=result.release.prerelease,
                now=now_dt,
            ):
                self.log_manager.info(
                    "UPDATE",
                    "Notifikasi Ditunda",
                    f"Notifikasi pembaruan v{result.release.version.normalized} masih dalam periode tunda 24 jam.",
                )
                return
            self.statusBar().showMessage(result.message, 6000)
            self.log_manager.info("UPDATE", "Pembaruan Tersedia", result.message)
            self._show_update_notification(result)
            return

        self._restore_update_check_action()
        self.statusBar().showMessage(result.message, 6000)
        self.log_manager.info("UPDATE", "Pembaruan Tersedia", result.message)
        self._open_update_dialog(result)

    def _on_update_up_to_date(self, result: UpdateCheckResult) -> None:
        if self._is_closing or self._was_closed:
            return
        if self._update_check_is_automatic:
            self._update_prefs = record_check_timestamp(
                self._update_prefs, now=self._now_provider()
            )
            self._persist_update_preferences()
            self.log_manager.info("UPDATE", "Status Versi (Otomatis)", result.message)
            return

        self._restore_update_check_action()
        self.statusBar().showMessage(result.message, 5000)
        self.log_manager.info("UPDATE", "Status Versi", result.message)
        QMessageBox.information(
            self,
            "Pembaruan HILALONE",
            result.message,
        )

    def _on_update_check_failed(self, err_msg: str) -> None:
        if self._is_closing or self._was_closed:
            return
        if self._update_check_is_automatic:
            self._update_prefs = record_check_timestamp(
                self._update_prefs, now=self._now_provider()
            )
            self._persist_update_preferences()
            logging.warning("Pemeriksaan pembaruan otomatis gagal: %s", err_msg)
            self.log_manager.warning("UPDATE", "Cek Pembaruan Otomatis Gagal", err_msg)
            return

        self._restore_update_check_action()
        self.statusBar().showMessage(f"Pemeriksaan pembaruan gagal: {err_msg}", 6000)
        self.log_manager.warning("UPDATE", "Gagal Memeriksa Pembaruan", err_msg)
        QMessageBox.warning(
            self,
            "Gagal Memeriksa Pembaruan",
            err_msg,
        )

    def _on_update_check_cancelled(self, msg: str) -> None:
        if self._is_closing or self._was_closed:
            return
        if self._update_check_is_automatic:
            return
        self._restore_update_check_action()
        self.statusBar().showMessage(msg, 4000)

    def _on_update_worker_finished(self) -> None:
        from hilalone.updates.update_worker import UpdateWorker

        worker = self.sender()
        if isinstance(worker, UpdateWorker):
            worker.wait(500)
            if self._update_worker is worker:
                self._update_worker = None
            worker.deleteLater()

    # ------------------------------------------------- AHD ALPHA CONTROLLER
    def _ensure_ahd_detector(self) -> AhdDetector:
        """Memperoleh instance singleton AhdDetector secara lazy (hanya saat AHD digunakan)."""
        if self._ahd_detector is None:
            from hilalone.ahd.detector import get_shared_ahd_detector

            self._ahd_detector = get_shared_ahd_detector()
        return self._ahd_detector

    @staticmethod
    def _step_ahd_d4(state: tuple[int, bool], op: str) -> tuple[int, bool]:
        """Memperbarui representasi kanonik orientasi D4 (rot_cw_0..3, flip_h) setelah rotasi/flip."""
        rot, fh = int(state[0]) % 4, bool(state[1])
        if op == "cw":
            return (((rot - 1) if fh else (rot + 1)) % 4, fh)
        if op == "ccw":
            return (((rot + 1) if fh else (rot - 1)) % 4, fh)
        if op == "flip_h":
            return (rot, not fh)
        if op == "flip_v":
            return ((rot + 2) % 4, not fh)
        return (rot, fh)

    def _transform_ahd_boxes(
        self,
        boxes: tuple[Any, ...],
        op: str,
        old_w: int,
        old_h: int,
    ) -> tuple[Any, ...]:
        """Mentransformasikan koordinat kotak AHD secara presisi mengikuti operasi geometri citra."""
        if not boxes:
            return ()
        if op == "cw":
            return tuple(b.rotated_cw(old_h) for b in boxes)
        if op == "ccw":
            return tuple(b.rotated_ccw(old_w) for b in boxes)
        if op == "flip_h":
            return tuple(b.flipped_horizontal(old_w) for b in boxes)
        if op == "flip_v":
            return tuple(b.flipped_vertical(old_h) for b in boxes)
        return boxes

    def _refresh_ahd_button_style(self) -> None:
        """Memaksa Qt mengevaluasi ulang QSS properti dinamis ``ahdState`` pada tombol AHD."""
        btn = getattr(self, "btn_quick_ahd", None)
        if btn is None:
            return
        style = btn.style()
        if style is not None:
            style.unpolish(btn)
            style.polish(btn)
        btn.update()

    def _set_ahd_button_state(
        self,
        status: AhdStatus,
        *,
        result: AhdInferenceResult | None = None,
        error_message: str | None = None,
    ) -> None:
        """Menyelaraskan teks, status checkable, properti QSS, dan tooltip tombol AHD."""
        self._ahd_status = status
        btn = getattr(self, "btn_quick_ahd", None)
        if btn is None:
            return

        btn.blockSignals(True)
        try:
            if status == AhdStatus.ON:
                btn.setText("")
                btn.setChecked(True)
                btn.setProperty("ahdState", "on")
                if result is not None:
                    btn.setToolTip(
                        f"AHD: ON — {AHD_TOOLTIP_TEXT}\n\n"
                        f"Kandidat terdeteksi: {result.object_count} | Perangkat: {result.inference_device.upper()} | "
                        f"Waktu inferensi: {result.inference_duration_s * 1000.0:.1f} ms\n"
                        f"{AHD_ALPHA_DISCLAIMER}"
                    )
                else:
                    btn.setToolTip(f"AHD: ON — {AHD_TOOLTIP_TEXT}\n\n{AHD_ALPHA_DISCLAIMER}")
            elif status == AhdStatus.PROCESSING:
                btn.setText("")
                btn.setChecked(True)
                btn.setProperty("ahdState", "processing")
                btn.setToolTip(
                    f"AHD: Proses... — {AHD_TOOLTIP_TEXT}\n\nStatus: Mendeteksi kandidat hilal...\n"
                    "Klik lagi untuk menyembunyikan overlay sementara."
                )
            elif status == AhdStatus.ERROR:
                btn.setText("")
                btn.setChecked(False)
                btn.setProperty("ahdState", "error")
                detail = error_message or self._active_ahd_error or "Inferensi AHD gagal."
                btn.setToolTip(f"AHD: Error — {AHD_TOOLTIP_TEXT}\n\nGalat: {detail}\nKlik untuk mencoba lagi.")
            else:
                btn.setText("")
                btn.setChecked(False)
                btn.setProperty("ahdState", "off")
                btn.setToolTip(f"AHD: OFF — {AHD_TOOLTIP_TEXT}")
        finally:
            btn.blockSignals(False)

        conf_btn = getattr(self, "btn_ahd_conf", None)
        if conf_btn is not None:
            conf_btn.setEnabled(status != AhdStatus.PROCESSING)

        self._refresh_ahd_button_style()

    @staticmethod
    def _format_ahd_conf_short(conf: float) -> str:
        """Memformat nilai confidence AHD secara ringkas (mis. 0.294, 0.20, 0.15, 0.45)."""
        if abs(conf - 0.294) < 1e-4:
            return "0.294"
        return f"{conf:.2f}"

    def _refresh_ahd_conf_indicator(self) -> None:
        """Memperbarui indikator mode scan & nilai confidence aktif pada header dan menu preset AHD."""
        conf_val = float(self._ahd_params.conf)
        scan_mode = str(self._ahd_params.scan_mode)
        short_txt = self._format_ahd_conf_short(conf_val)
        matched_label = f"{conf_val:.3f} — Custom"
        for p_val, p_label in AHD_CONFIDENCE_PRESETS:
            is_match = abs(conf_val - float(p_val)) < 1e-4
            act = self._ahd_conf_actions.get(float(p_val))
            if act is not None:
                act.blockSignals(True)
                act.setChecked(is_match)
                act.blockSignals(False)
            if is_match:
                matched_label = p_label

        matched_mode_label = "Standard Scan"
        mode_actions = getattr(self, "_ahd_mode_actions", {})
        for m_val, m_label in AHD_SCAN_MODE_PRESETS:
            is_mode_match = (scan_mode == m_val) or (
                m_val == AHD_SCAN_MODE_DEEP and scan_mode == AHD_SCAN_MODE_DEEP_FULL
            )
            m_act = mode_actions.get(str(m_val))
            if m_act is not None:
                m_act.blockSignals(True)
                m_act.setChecked(is_mode_match)
                m_act.blockSignals(False)
            if is_mode_match:
                matched_mode_label = m_label

        conf_btn = getattr(self, "btn_ahd_conf", None)
        if conf_btn is not None:
            conf_btn.setText("")
            mode_short_tag = f"Deep · {short_txt}" if scan_mode in (AHD_SCAN_MODE_DEEP, AHD_SCAN_MODE_DEEP_FULL) else f"Conf: {short_txt}"
            conf_btn.setProperty("ahdConfLabel", mode_short_tag)
            conf_btn.setToolTip(
                f"Pengaturan AHD ({mode_short_tag})\n"
                f"Mode AHD aktif: {matched_mode_label}\n"
                f"Ambang Confidence AHD aktif: {matched_label}\n"
                "Klik untuk memilih Standard Scan / Deep Scan (Multi-View TTA) atau preset sensitivitas "
                "(tidak mengubah citra sumber)."
            )

    def set_ahd_scan_mode(self, new_mode: str) -> None:
        """Mengubah mode pemindaian AHD (Standard Scan / Deep Scan Multi-View TTA)."""
        if self._ahd_status == AhdStatus.PROCESSING:
            return
        mode_clean = str(new_mode).strip().lower()
        if mode_clean not in (AHD_SCAN_MODE_STANDARD, AHD_SCAN_MODE_DEEP, AHD_SCAN_MODE_DEEP_FULL):
            return
        if mode_clean == str(self._ahd_params.scan_mode):
            self._refresh_ahd_conf_indicator()
            return

        self._ahd_params = replace(self._ahd_params, scan_mode=mode_clean)
        self._refresh_ahd_conf_indicator()
        mode_title = "Deep Scan (Multi-View TTA)" if mode_clean != AHD_SCAN_MODE_STANDARD else "Standard Scan"
        self.log_manager.verbose(
            LogModule.AHD,
            f"Mode pemindaian AHD diubah ke {mode_title}.",
            details={
                "scan_mode": mode_clean,
                "conf": self._ahd_params.conf,
                "imgsz": self._ahd_params.imgsz,
                "iou": self._ahd_params.iou,
            },
        )
        self.statusBar().showMessage(f"Mode AHD diubah ke {mode_title}.", 3500)
        if self._ahd_enabled and self.viewer.has_image():
            self._sync_ahd_for_current_view()

    def set_ahd_confidence_threshold(self, new_conf: float) -> None:
        """Mengubah ambang display confidence AHD dan menyegarkan hasil bila AHD sedang aktif."""
        if self._ahd_status == AhdStatus.PROCESSING:
            return
        clamped = max(0.01, min(1.0, float(new_conf)))
        if abs(clamped - float(self._ahd_params.conf)) < 1e-6:
            self._refresh_ahd_conf_indicator()
            return

        self._ahd_params = replace(self._ahd_params, conf=clamped)
        self._refresh_ahd_conf_indicator()
        self.log_manager.verbose(
            LogModule.AHD,
            f"Ambang confidence tampilan AHD diubah ke {self._format_ahd_conf_short(clamped)}.",
            details={
                "conf": clamped,
                "scan_mode": self._ahd_params.scan_mode,
                "imgsz": self._ahd_params.imgsz,
                "iou": self._ahd_params.iou,
            },
        )
        self.statusBar().showMessage(
            f"Ambang confidence AHD diubah ke {self._format_ahd_conf_short(clamped)}.",
            3000,
        )
        if self._ahd_enabled and self.viewer.has_image():
            self._sync_ahd_for_current_view()

    def _reset_ahd_to_off(self, *, reason: str = "") -> None:
        """Mereset status AHD ke OFF saat citra/frame diganti atau ditutup tanpa menghapus cache sesi."""
        if self._ahd_worker is not None and self._ahd_worker.isRunning():
            self._stale_ahd_workers.append(self._ahd_worker)
            self._ahd_worker = None
        was_active = self._ahd_enabled or self._ahd_status in (
            AhdStatus.ON,
            AhdStatus.PROCESSING,
            AhdStatus.ERROR,
        )
        self._ahd_enabled = False
        self._active_ahd_key_str = None
        self._active_ahd_error = None
        if hasattr(self, "viewer"):
            self.viewer.clear_ahd_detections()
        self._set_ahd_button_state(AhdStatus.OFF)
        if was_active and hasattr(self, "log_manager"):
            note = f" ({reason})" if reason else ""
            self.log_manager.verbose(
                LogModule.AHD,
                f"AHD otomatis direset ke OFF{note}; cache inferensi sesi dipertahankan.",
            )

    def _reset_ahd_on_image_closed(self) -> None:
        """Menonaktifkan overlay AHD saat citra ditutup sambil mempertahankan cache sesi."""
        self._reset_ahd_to_off(reason="citra ditutup")

    def _build_active_ahd_payload(
        self,
        orientation_override: tuple[int, bool] | None = None,
    ) -> tuple[np.ndarray, AhdImageIdentity, np.ndarray | None, bool, str | None, str] | None:
        """Membangun payload array aktif serta identitas unik AHD tanpa tangkapan layar GUI."""
        if not hasattr(self, "viewer") or not self.viewer.has_image():
            return None

        raw_data: np.ndarray | None = None
        demosaiced_rgb: np.ndarray | None = None
        is_cfa = False
        cfa_pattern: str | None = None
        revision_id = "ORIGINAL"
        revision_counter = 0

        if self._ahd_curves_active:
            raw_data = self.viewer.scientific_data()
            revision_id = "CURVED"
            revision_counter = int(self._ahd_curves_rev_counter)
        elif self._ahd_viewing_layer == "PIPELINE" and self._last_pipeline_result is not None:
            pipe = self._last_pipeline_result
            mode = PreviewMode.ORIGINAL if self._is_showing_before else self._preview_mode
            if mode == PreviewMode.ORIGINAL:
                raw_data = pipe.original_data
                revision_id = "ORIGINAL"
                revision_counter = 0
                demosaiced_rgb = self._active_demosaiced_rgb
                is_cfa = bool(self._active_is_cfa_mosaic and raw_data is not None and raw_data.ndim == 2)
                cfa_pattern = self._active_cfa_pattern_str
            elif mode == PreviewMode.BACKGROUND_MODEL:
                raw_data = pipe.background_model
                revision_id = "BACKGROUND_MODEL"
                revision_counter = int(self._ahd_pipeline_rev_counter)
                is_cfa = bool(pipe.is_cfa_mosaic and raw_data is not None and raw_data.ndim == 2)
                cfa_pattern = pipe.cfa_pattern_str
            elif mode == PreviewMode.BACKGROUND_CORRECTED:
                raw_data = pipe.linear_result
                revision_id = "BACKGROUND_CORRECTED"
                revision_counter = int(self._ahd_pipeline_rev_counter)
                is_cfa = bool(pipe.is_cfa_mosaic and raw_data is not None and raw_data.ndim == 2)
                cfa_pattern = pipe.cfa_pattern_str
            elif mode == PreviewMode.ENHANCED:
                raw_data = pipe.enhanced_result
                revision_id = "ENHANCED"
                revision_counter = int(self._ahd_pipeline_rev_counter)
                is_cfa = bool(pipe.is_cfa_mosaic and raw_data is not None and raw_data.ndim == 2)
                cfa_pattern = pipe.cfa_pattern_str
            else:
                raw_data = pipe.display_result
                revision_id = "FINAL_DISPLAY"
                revision_counter = int(self._ahd_pipeline_rev_counter)
                is_cfa = bool(pipe.is_cfa_mosaic and raw_data is not None and raw_data.ndim == 2)
                cfa_pattern = pipe.cfa_pattern_str
        elif self._ahd_viewing_layer == "STACKED" and self._last_stacking_result is not None and not self._is_showing_before:
            raw_data = self._last_stacking_result.stacked_scientific_data
            revision_id = "STACKED"
            revision_counter = int(self._ahd_stacking_rev_counter)
            is_cfa = bool(self._active_is_cfa_mosaic and raw_data is not None and raw_data.ndim == 2)
            cfa_pattern = self._active_cfa_pattern_str
        else:
            mode = PreviewMode.ORIGINAL if self._is_showing_before else self._preview_mode
            if mode != PreviewMode.ORIGINAL and mode in self._on_the_fly_preview_arrays:
                raw_data = self._on_the_fly_preview_arrays[mode]
                revision_id = f"ONTHEFLY_{mode.value}"
                revision_counter = 0
                is_cfa = bool(self._active_is_cfa_mosaic and raw_data is not None and raw_data.ndim == 2)
                cfa_pattern = self._active_cfa_pattern_str
            else:
                raw_data = (
                    self._active_raw_scientific_data
                    if self._active_raw_scientific_data is not None
                    else self._get_current_active_scientific_data()
                )
                sub_tag = self._active_source_subindex_tag
                if sub_tag and ("page=-1;hdu=-1" not in sub_tag):
                    revision_id = f"ORIGINAL[{sub_tag}]"
                else:
                    revision_id = "ORIGINAL"
                revision_counter = 0
                demosaiced_rgb = self._active_demosaiced_rgb
                is_cfa = bool(self._active_is_cfa_mosaic)
                cfa_pattern = self._active_cfa_pattern_str

        import numpy as np

        if raw_data is None or not isinstance(raw_data, np.ndarray) or raw_data.size == 0:
            return None

        source_kind = "MEMORY_DERIVED"
        normalized_path: str | None = None
        file_size: int | None = None
        file_mtime_ns: int | None = None
        frame_index: int | None = None
        display_label = self._current_file_name or "Citra Aktif"

        entries = self.sequence_manager.entries
        cur_idx = self.sequence_manager.current_index
        if entries and 0 <= cur_idx < len(entries):
            entry = entries[cur_idx]
            mode_in = self.sequence_manager.input_mode
            if mode_in == InputMode.VIDEO:
                source_kind = "VIDEO_FRAME"
            elif mode_in == InputMode.SER:
                source_kind = "SER_FRAME"
            elif mode_in == InputMode.MULTI:
                source_kind = "SEQUENCE_FRAME"
            else:
                source_kind = "FILE"

            frame_index = int(entry.frame_index)
            if entry.source_path is not None:
                try:
                    resolved_src = entry.source_path.resolve()
                    normalized_path = str(resolved_src).lower()
                    if resolved_src.is_file():
                        st = resolved_src.stat()
                        file_size = int(st.st_size)
                        file_mtime_ns = int(st.st_mtime_ns)
                except OSError:
                    normalized_path = str(entry.source_path).lower()
            display_label = f"{entry.file_name} (frame #{frame_index + 1}, {revision_id})"

        h, w = int(raw_data.shape[0]), int(raw_data.shape[1])
        if demosaiced_rgb is not None and demosaiced_rgb.ndim >= 2:
            h, w = int(demosaiced_rgb.shape[0]), int(demosaiced_rgb.shape[1])

        rot_val, fh_val = orientation_override if orientation_override is not None else self._ahd_view_d4
        identity = AhdImageIdentity(
            source_kind=source_kind,
            normalized_path=normalized_path,
            file_size=file_size,
            file_mtime_ns=file_mtime_ns,
            frame_index=frame_index,
            width=w,
            height=h,
            revision_id=revision_id,
            revision_counter=revision_counter,
            orientation_token=(int(rot_val) % 4, bool(fh_val), False),
        )
        return (raw_data, identity, demosaiced_rgb, is_cfa, cfa_pattern, display_label)

    def _on_viewer_geometry_transformed(self, op: str, old_w: int, old_h: int) -> None:
        """Menjaga kunci cache dan koordinat AHD saat citra diputar/dibalik pada viewer."""
        prev_d4 = self._ahd_view_d4
        new_d4 = self._step_ahd_d4(prev_d4, op)
        self._ahd_view_d4 = new_d4

        payload = self._build_active_ahd_payload()
        if payload is None:
            return
        _raw_data, new_identity, _dem, _cfa, _pat, _label = payload

        # Jika hasil deteksi orientasi sebelumnya tersedia, simpan hasil tertransformasi ke kunci baru
        try:
            detector = self._ensure_ahd_detector()
            fp = detector.current_model_fingerprint()
        except Exception:
            fp = None

        if fp is not None:
            new_key = AhdCacheKey.from_parts(new_identity, fp, self._ahd_params)
            if self._ahd_cache.get(new_key) is None:
                prev_boxes = self.viewer.ahd_detections()
                if self._ahd_enabled and self._ahd_status == AhdStatus.ON and prev_boxes:
                    prev_ident = replace(
                        new_identity,
                        width=old_w if op in ("cw", "ccw") else new_identity.width,
                        height=old_h if op in ("cw", "ccw") else new_identity.height,
                        orientation_token=(int(prev_d4[0]) % 4, bool(prev_d4[1]), False),
                    )
                    prev_key = AhdCacheKey.from_parts(prev_ident, fp, self._ahd_params)
                    prev_res = self._ahd_cache.get(prev_key)
                    if prev_res is not None:
                        rot_result = replace(
                            prev_res,
                            image_identity=new_identity.image_identity,
                            dimensions=(new_identity.width, new_identity.height),
                            boxes=prev_boxes,
                        )
                        self._ahd_cache.put(new_key, rot_result)

        if self._ahd_enabled:
            self._sync_ahd_for_current_view()

    def _on_ahd_toggle_clicked(self, checked: bool) -> None:
        """Handler tombol toggle inline AHD ALPHA pada header MainWindow."""
        if not self.viewer.has_image():
            self._ahd_enabled = False
            self.viewer.clear_ahd_detections()
            self._set_ahd_button_state(AhdStatus.OFF)
            self.statusBar().showMessage(
                "Buka citra atau frame terlebih dahulu untuk menjalankan AHD.",
                3500,
            )
            self.log_manager.warning(
                LogModule.AHD,
                "AHD toggled with no active image loaded.",
            )
            return

        if checked:
            self._ahd_enabled = True
            self._active_ahd_error = None
            self.log_manager.timeline_tracker.record_user_action(
                "AHD_ENABLED",
                module="AHD",
                details={"target": self._current_file_name or "Citra Aktif"},
            )
            self.log_manager.verbose(
                LogModule.AHD,
                f"AHD diaktifkan untuk '{self._current_file_name or 'Citra Aktif'}'.",
            )
            self._sync_ahd_for_current_view()
        else:
            self._ahd_enabled = False
            self._active_ahd_error = None
            self.viewer.set_ahd_overlay_visible(False)
            self._set_ahd_button_state(AhdStatus.OFF)
            self.statusBar().showMessage(
                "AHD: OFF (overlay disembunyikan; hasil tetap tersimpan di cache sesi).",
                3000,
            )
            self.log_manager.verbose(
                LogModule.AHD,
                "AHD dimatikan (overlay disembunyikan; cache inferensi sesi dipertahankan).",
            )

    def _sync_ahd_for_current_view(self) -> None:
        """Menyelaraskan tampilan/cache/inferensi AHD terhadap citra atau frame aktif saat ini."""
        if not self.viewer.has_image():
            self._ahd_enabled = False
            self._active_ahd_key_str = None
            self.viewer.clear_ahd_detections()
            self._set_ahd_button_state(AhdStatus.OFF)
            return

        if not self._ahd_enabled:
            self.viewer.set_ahd_overlay_visible(False)
            self._set_ahd_button_state(AhdStatus.OFF)
            return

        payload = self._build_active_ahd_payload()
        if payload is None:
            self._ahd_enabled = False
            err_msg = "Data citra aktif tidak tersedia atau tidak valid untuk dianalisis oleh AHD."
            self._active_ahd_error = err_msg
            self.viewer.clear_ahd_detections()
            self._set_ahd_button_state(AhdStatus.ERROR, error_message=err_msg)
            self.statusBar().showMessage(f"AHD Error: {err_msg}", 5000)
            self.log_manager.error(LogModule.AHD, err_msg)
            return

        raw_data, identity, demosaiced_rgb, is_cfa, cfa_pattern, display_label = payload

        try:
            detector = self._ensure_ahd_detector()
            model_fp = detector.current_model_fingerprint()
        except Exception as exc:
            self._ahd_enabled = False
            err_msg = str(exc) or "Gagal memverifikasi model AHD."
            self._active_ahd_error = err_msg
            self.viewer.clear_ahd_detections()
            self._set_ahd_button_state(AhdStatus.ERROR, error_message=err_msg)
            self.statusBar().showMessage(f"AHD Error: {err_msg}", 6000)
            self.log_manager.error(LogModule.AHD, f"Model AHD gagal disiapkan: {err_msg}", exc=exc)
            return

        self._ahd_cache.invalidate_mismatched_model(model_fp)
        cache_key = AhdCacheKey.from_parts(identity, model_fp, self._ahd_params)
        key_str = cache_key.as_string()
        self._active_ahd_key_str = key_str
        self._active_ahd_display_label = display_label

        # 1. Periksa display cache persisten terlebih dahulu
        cached = self._ahd_cache.get(cache_key)
        if cached is None:
            # 1b. Cek diagnostic cache terpisah agar ganti threshold tidak memicu inferensi ulang bila valid
            diag_cached = self._ahd_cache.get_diagnostic(cache_key.to_diagnostic_key())
            if diag_cached is not None:
                req_conf = float(self._ahd_params.conf)
                can_refilter_diag = (
                    self._ahd_params.scan_mode != AHD_SCAN_MODE_DEEP
                    or diag_cached.views_executed >= 16
                    or any(b.confidence >= req_conf for b in diag_cached.diagnostic_boxes)
                )
                if can_refilter_diag:
                    filtered_boxes = tuple(
                        b for b in diag_cached.diagnostic_boxes if b.confidence >= req_conf
                    )
                    if filtered_boxes:
                        d_status = "DETECTED"
                    elif diag_cached.diagnostic_boxes:
                        d_status = "REJECTED_BY_THRESHOLD"
                    else:
                        d_status = "NO_CANDIDATE"
                    cached = replace(
                        diag_cached,
                        params=self._ahd_params,
                        boxes=filtered_boxes,
                        diagnostic_status=d_status,
                    )
                    self._ahd_cache.put(cache_key, cached)

        if cached is not None:
            self.viewer.set_ahd_detections(cached.boxes, visible=True)
            self._sync_quantitative_ahd_bbox()
            self._set_ahd_button_state(AhdStatus.ON, result=cached)
            mode_short = "Deep Scan" if cached.scan_mode != AHD_SCAN_MODE_STANDARD else "Standard"
            if cached.object_count > 0:
                self.statusBar().showMessage(
                    f"AHD ON ({mode_short}, cache, conf={cached.params.conf:.3f}): {cached.object_count} kandidat "
                    f"pada {display_label} — hasil prediksi AI perlu verifikasi manusia.",
                    4500,
                )
            elif cached.max_diagnostic_confidence is not None:
                self.statusBar().showMessage(
                    f"AHD ON ({mode_short}, cache, conf={cached.params.conf:.3f}): 0 kandidat lolos "
                    f"(skor tertinggi: {cached.max_diagnostic_confidence:.4f}) pada {display_label}.",
                    5000,
                )
            else:
                self.statusBar().showMessage(
                    f"AHD ON ({mode_short}, cache, conf={cached.params.conf:.3f}): 0 kandidat pada {display_label}.",
                    4000,
                )
            log_ahd_inference_result(
                self.log_manager,
                cached,
                display_label=display_label,
                from_cache=True,
                cache_key_str=key_str,
            )
            return

        # 2. Cegah inferensi ganda untuk citra/frame/revisi yang sama
        if self._ahd_worker is not None and self._ahd_worker.isRunning():
            if self._ahd_worker.cache_key_str == key_str:
                self.viewer.set_ahd_overlay_visible(False)
                self._set_ahd_button_state(AhdStatus.PROCESSING)
                self.statusBar().showMessage(f"Mendeteksi kandidat hilal pada {display_label}...")
                self.log_manager.debug(
                    LogModule.AHD,
                    f"Duplicate AHD inference prevented for active key: {key_str}",
                    details={"cache_key": key_str},
                )
                return
            # Pekerja lama milik frame/citra sebelumnya; simpan di _stale_ahd_workers hingga selesai
            self._stale_ahd_workers.append(self._ahd_worker)
            self._ahd_worker = None

        # 3. Mulai inferensi asinkron baru tanpa membekukan GUI
        if not detector.is_loaded:
            model_label = getattr(detector, "active_model_name", "YOLO11n AHD ALPHA")
            self.log_manager.verbose(
                LogModule.AHD,
                f"Memuat bobot {model_label} ke memori (lazy load 1× per sesi).",
            )
        self.viewer.set_ahd_detections((), visible=False)
        self._set_ahd_button_state(AhdStatus.PROCESSING)
        scan_label = "Deep Scan (Multi-View TTA)" if self._ahd_params.scan_mode != AHD_SCAN_MODE_STANDARD else "Standard Scan"
        self.statusBar().showMessage(f"Menjalankan AHD {scan_label} pada {display_label}...")
        self.log_manager.verbose(
            LogModule.AHD,
            f"AHD {scan_label} dimulai | {display_label}",
            details={
                "cache_hit": False,
                "scan_mode": self._ahd_params.scan_mode,
                "dimensions": f"{identity.width}x{identity.height}",
                "imgsz": self._ahd_params.imgsz,
                "conf": self._ahd_params.conf,
                "iou": self._ahd_params.iou,
                "cache_key": key_str,
            },
        )
        self._start_ahd_worker(
            cache_key_str=key_str,
            cache_key=cache_key,
            identity=identity,
            detector=detector,
            raw_data=raw_data,
            demosaiced_rgb=demosaiced_rgb,
            is_cfa_mosaic=is_cfa,
            cfa_pattern_str=cfa_pattern,
        )

    def _start_ahd_worker(
        self,
        *,
        cache_key_str: str,
        cache_key: AhdCacheKey,
        identity: AhdImageIdentity,
        detector: AhdDetector,
        raw_data: np.ndarray,
        demosaiced_rgb: np.ndarray | None,
        is_cfa_mosaic: bool,
        cfa_pattern_str: str | None,
    ) -> None:
        """Membuat dan menjalankan worker QThread asinkron untuk inferensi AHD."""
        from hilalone.gui.ahd_worker import AhdWorker

        worker = AhdWorker(
            cache_key_str=cache_key_str,
            cache_key=cache_key,
            identity=identity,
            detector=detector,
            params=self._ahd_params,
            raw_data=raw_data,
            demosaiced_rgb=demosaiced_rgb,
            is_cfa_mosaic=is_cfa_mosaic,
            cfa_pattern_str=cfa_pattern_str,
            parent=self,
        )
        worker.inference_finished.connect(self._on_ahd_inference_finished)
        worker.inference_failed.connect(self._on_ahd_inference_failed)
        worker.progress_updated.connect(self._on_ahd_progress_updated)
        worker.finished.connect(lambda w=worker: self._on_ahd_worker_finished(w))
        self._ahd_worker = worker
        worker.start()

    def _on_ahd_progress_updated(self, key_str: str, message: str) -> None:
        """Memperbarui progres tahapan Deep Scan AHD pada status bar tanpa membekukan GUI."""
        if getattr(self, "_is_closing", False):
            return
        if self._ahd_enabled and self._active_ahd_key_str == key_str and self._ahd_status == AhdStatus.PROCESSING:
            self.statusBar().showMessage(message)

    def _on_ahd_worker_finished(self, worker: Any) -> None:
        """Membersihkan referensi worker AHD setelah QThread selesai dengan aman."""
        if self._ahd_worker is worker:
            self._ahd_worker = None
        if worker in self._stale_ahd_workers:
            self._stale_ahd_workers.remove(worker)
        worker.deleteLater()

    def _on_ahd_inference_finished(
        self,
        key_str: str,
        cache_key: AhdCacheKey,
        result: AhdInferenceResult,
    ) -> None:
        """Menyimpan hasil inferensi ke display & diagnostic cache dan menampilkan overlay bila aktif."""
        if getattr(self, "_is_closing", False):
            return

        self._ahd_cache.put(cache_key, result)
        diag_key = cache_key.to_diagnostic_key()
        existing_diag = self._ahd_cache.get_diagnostic(diag_key)
        if existing_diag is None or result.views_executed >= existing_diag.views_executed:
            self._ahd_cache.put_diagnostic(diag_key, result)

        duration_ms = result.inference_duration_s * 1000.0
        mode_short = "Deep Scan" if result.scan_mode != AHD_SCAN_MODE_STANDARD else "Standard Scan"
        target_lbl = getattr(self, "_active_ahd_display_label", "") or (self._current_file_name or "")
        log_ahd_inference_result(
            self.log_manager,
            result,
            display_label=target_lbl,
            from_cache=False,
            cache_key_str=key_str,
        )

        # Pastikan overlay hanya tampil jika AHD masih ON dan citra/frame aktif belum berpindah
        if self._ahd_enabled and self._active_ahd_key_str == key_str and self.viewer.has_image():
            self.viewer.set_ahd_detections(result.boxes, visible=True)
            self._sync_quantitative_ahd_bbox()
            self._set_ahd_button_state(AhdStatus.ON, result=result)
            if result.object_count > 0:
                self.statusBar().showMessage(
                    f"AHD ON ({mode_short}, conf={result.params.conf:.3f}, {result.views_executed} view): "
                    f"{result.object_count} kandidat terdeteksi ({result.inference_device.upper()}, {duration_ms:.0f} ms) "
                    "— verifikasi manusia diperlukan.",
                    5500,
                )
            elif result.max_diagnostic_confidence is not None:
                self.statusBar().showMessage(
                    f"AHD ON ({mode_short}, conf={result.params.conf:.3f}, {result.views_executed} view): "
                    f"0 kandidat lolos threshold (tertinggi sebelum threshold: {result.max_diagnostic_confidence:.4f}, "
                    f"{duration_ms:.0f} ms).",
                    5500,
                )
            else:
                self.statusBar().showMessage(
                    f"AHD ON ({mode_short}, conf={result.params.conf:.3f}, {result.views_executed} view): "
                    f"Tidak ada kandidat di atas batas diagnostik ({result.inference_device.upper()}, {duration_ms:.0f} ms).",
                    4500,
                )

    def _sync_quantitative_ahd_bbox(self) -> None:
        """Menyinkronkan bounding box AHD terkuat ke jendela Quantitative Analysis bila sedang terbuka."""
        qwin = getattr(self, "quantitative_window", None)
        if qwin is None or not hasattr(qwin, "update_ahd_bbox"):
            return
        ahd_bbox: tuple[float, float, float, float] | None = None
        dets = getattr(self.viewer, "_ahd_boxes", None) or ()
        if dets:
            top_det = max(dets, key=lambda d: float(getattr(d, "confidence", 0.0)))
            ahd_bbox = (
                float(getattr(top_det, "x1", 0.0)),
                float(getattr(top_det, "y1", 0.0)),
                float(getattr(top_det, "x2", 0.0)),
                float(getattr(top_det, "y2", 0.0)),
            )
        qwin.update_ahd_bbox(ahd_bbox)

    def _on_ahd_inference_failed(self, key_str: str, error_message: str) -> None:
        """Menangani kegagalan inferensi AHD tanpa membuat GUI macet pada status PROCESSING."""
        if getattr(self, "_is_closing", False):
            return

        clean_err = error_message.strip() or "Terjadi galat saat menjalankan inferensi AHD."
        self.log_manager.error(
            LogModule.AHD,
            f"AHD inference failed: {clean_err}",
            details={"error": clean_err},
        )

        if self._ahd_enabled and self._active_ahd_key_str == key_str:
            self._ahd_enabled = False
            self._active_ahd_error = clean_err
            self.viewer.clear_ahd_detections()
            self._set_ahd_button_state(AhdStatus.ERROR, error_message=clean_err)
            self.statusBar().showMessage(f"AHD Error: {clean_err}", 6500)

    def _close_for_installer_update(self) -> None:
        """Menutup jendela utama secara normal agar installer Inno Setup dapat berjalan."""
        self.close()

    def closeEvent(self, event: Any) -> None:  # noqa: N802
        """Menyimpan preferensi tema dan menghentikan timer/worker pembaruan dengan aman."""
        self._is_closing = True
        self._was_closed = True
        if getattr(self, "_startup_update_timer", None) is not None:
            self._startup_update_timer.stop()
        if getattr(self, "_reminder_update_timer", None) is not None:
            self._reminder_update_timer.stop()

        notif = getattr(self, "update_notification_dialog", None)
        if notif is not None:
            notif.blockSignals(True)
            notif.close()
            self.update_notification_dialog = None

        worker = getattr(self, "_update_worker", None)
        if worker is not None:
            if worker.isRunning():
                worker.request_cancel()
            worker.wait(2000)

        ahd_worker = getattr(self, "_ahd_worker", None)
        if ahd_worker is not None:
            ahd_worker.request_abort()
            if ahd_worker.isRunning():
                ahd_worker.wait(1500)
        for stale_w in list(getattr(self, "_stale_ahd_workers", [])):
            stale_w.request_abort()
            if stale_w.isRunning():
                stale_w.wait(1500)

        if getattr(self, "quantitative_window", None) is not None:
            self.quantitative_window.close()
        if getattr(self, "update_dialog", None) is not None:
            self.update_dialog.cancel_active_download()
            self.update_dialog.close()
        if "PYTEST_CURRENT_TEST" not in os.environ and hasattr(self, "storage_manager"):
            from hilalone.gui.resources import get_user_log_dir

            self.storage_manager.session_log.flush_startup_fallback(get_user_log_dir() / "diagnostics")
        self._save_user_preferences()
        super().closeEvent(event)
