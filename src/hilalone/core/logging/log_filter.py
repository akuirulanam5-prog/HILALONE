"""Filter tampilan, tingkat verbosity, dan pencarian untuk HILALONE Scientific Processing Log V2.

Mendukung filter kategori domain (Bagian F):
  - All, Image, Processing, Calibration, Stacking, AHD, Save/Export, System, Warning/Error
Serta mempertahankan kompatibilitas filter severity:
  - Info, Success, Progress, Warning, Error, Critical, Debug
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Iterable

from hilalone.core.logging.log_event import (
    LogEvent,
    LogLevel,
    LogVerbosity,
)


class ConsoleFilterCategory(str, Enum):
    """Pilihan filter kategori & severity pada toolbar Console GUI."""

    ALL = "ALL"
    # Kategori domain utama (Bagian F)
    IMAGE = "IMAGE"
    PROCESSING = "PROCESSING"
    CALIBRATION = "CALIBRATION"
    STACKING = "STACKING"
    AHD = "AHD"
    EXPORT = "EXPORT"
    SYSTEM = "SYSTEM"
    WARNING_ERROR = "WARNING_ERROR"
    # Filter severity (kompatibilitas & penyaringan cepat)
    INFO = "INFO"
    SUCCESS = "SUCCESS"
    PROGRESS = "PROGRESS"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"
    DEBUG = "DEBUG"


_VERBOSITY_RANK: dict[LogVerbosity, int] = {
    LogVerbosity.NORMAL: 1,
    LogVerbosity.VERBOSE: 2,
    LogVerbosity.DEBUG: 3,
}

_DOMAIN_FILTER_TO_CATEGORY: dict[ConsoleFilterCategory, str] = {
    ConsoleFilterCategory.IMAGE: "IMAGE",
    ConsoleFilterCategory.PROCESSING: "PROCESSING",
    ConsoleFilterCategory.CALIBRATION: "CALIBRATION",
    ConsoleFilterCategory.STACKING: "STACKING",
    ConsoleFilterCategory.AHD: "AHD",
    ConsoleFilterCategory.EXPORT: "EXPORT",
    ConsoleFilterCategory.SYSTEM: "SYSTEM",
}


@dataclass(frozen=True)
class LogFilterCriteria:
    """Kriteria filter dan pencarian tampilan Console Log."""

    category: ConsoleFilterCategory = ConsoleFilterCategory.ALL
    verbosity: LogVerbosity = LogVerbosity.NORMAL
    search_query: str = ""
    run_id_filter: str | None = None
    module_filter: str | None = None
    preserve_historical_verbosity: bool = False

    def _passes_verbosity(self, event: LogEvent) -> bool:
        """Memeriksa apakah event lolos tingkat verbosity.

        - WARNING, ERROR, dan CRITICAL selalu tampil pada seluruh mode.
        - Event DEBUG hanya tampil pada mode DEBUG.
        - Event VERBOSE tampil pada mode VERBOSE dan DEBUG.
        """
        if event.level in (LogLevel.WARNING, LogLevel.ERROR, LogLevel.CRITICAL):
            return True
        req_rank = _VERBOSITY_RANK.get(event.min_verbosity, 1)
        cur_rank = _VERBOSITY_RANK.get(self.verbosity, 1)
        if req_rank <= cur_rank:
            return True
        if self.preserve_historical_verbosity:
            emitted_rank = _VERBOSITY_RANK.get(event.emitted_under_verbosity, 1)
            if req_rank <= emitted_rank:
                return True
        return False

    def matches(self, event: LogEvent) -> bool:
        """Memeriksa apakah sebuah ``LogEvent`` lolos kriteria filter saat ini."""
        # 1. Filter Run ID jika ditentukan secara spesifik
        if self.run_id_filter:
            q_run = self.run_id_filter.strip().lower()
            if q_run and q_run not in event.run_id.lower() and q_run not in event.session_id.lower():
                return False

        # 2. Filter Modul jika ditentukan secara spesifik
        if self.module_filter:
            q_mod = self.module_filter.strip().upper()
            if q_mod and event.module.upper() != q_mod and event.effective_category.upper() != q_mod:
                return False

        # 3. Filter Kategori Domain / Severity vs Verbosity
        if self.category == ConsoleFilterCategory.ALL:
            if not self._passes_verbosity(event):
                return False
        elif self.category in _DOMAIN_FILTER_TO_CATEGORY:
            target_cat = _DOMAIN_FILTER_TO_CATEGORY[self.category]
            if event.effective_category.upper() != target_cat:
                return False
            if not self._passes_verbosity(event):
                return False
        elif self.category == ConsoleFilterCategory.WARNING_ERROR:
            if event.level not in (LogLevel.WARNING, LogLevel.ERROR, LogLevel.CRITICAL):
                return False
        elif self.category == ConsoleFilterCategory.INFO:
            if event.level not in (LogLevel.INFO, LogLevel.SKIPPED, LogLevel.CANCELLED, LogLevel.SECTION):
                return False
            if not self._passes_verbosity(event):
                return False
        elif self.category == ConsoleFilterCategory.SUCCESS:
            if event.level != LogLevel.SUCCESS:
                return False
            if not self._passes_verbosity(event):
                return False
        elif self.category == ConsoleFilterCategory.PROGRESS:
            if event.level != LogLevel.PROGRESS:
                return False
            if not self._passes_verbosity(event):
                return False
        elif self.category == ConsoleFilterCategory.WARNING:
            if event.level != LogLevel.WARNING:
                return False
        elif self.category == ConsoleFilterCategory.ERROR:
            if event.level != LogLevel.ERROR:
                return False
        elif self.category == ConsoleFilterCategory.CRITICAL:
            if event.level != LogLevel.CRITICAL:
                return False
        elif self.category == ConsoleFilterCategory.DEBUG:
            if event.level != LogLevel.DEBUG:
                return False

        # 4. Pencarian kata kunci (file, fitur, model, confidence, event, error, modul, detail)
        query = self.search_query.strip().lower()
        if query:
            haystack_parts = [
                event.message.lower(),
                event.module.lower(),
                event.effective_category.lower(),
                event.level.value.lower(),
                event.event_type.value.lower(),
                event.run_id.lower(),
                event.session_id.lower(),
                event.action.lower(),
                event.detail_text.lower(),
            ]
            if event.raw_block:
                haystack_parts.append(event.raw_block.lower())
            if event.verbose_lines:
                haystack_parts.extend(v.lower() for v in event.verbose_lines)
            if event.debug_lines:
                haystack_parts.extend(d.lower() for d in event.debug_lines)
            if event.details:
                for k, v in event.details.items():
                    if v is not None:
                        haystack_parts.append(f"{str(k).lower()}={str(v).lower()}")
                        haystack_parts.append(str(v).lower())
            combined = " ".join(haystack_parts)
            if query not in combined:
                return False

        return True


def filter_log_events(
    events: Iterable[LogEvent],
    criteria: LogFilterCriteria,
) -> list[LogEvent]:
    """Menyaring daftar LogEvent berdasarkan ``LogFilterCriteria`` dengan mempertahankan urutan."""
    return [ev for ev in events if criteria.matches(ev)]
