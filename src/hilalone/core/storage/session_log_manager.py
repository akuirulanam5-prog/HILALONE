"""Manajer log sesi otomatis berbasis folder sumber (thread-safe, append-only, tanpa duplikasi)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import threading

from hilalone.core.storage.filename_generator import build_output_filename
from hilalone.core.storage.safe_file_writer import resolve_collision_path, validate_output_directory


class SourceSessionLogManager:
    """Mengelola file log sesi otomatis ``<sumber>_HILALONE_Log_<timestamp>.log`` di folder sumber.

    Perilaku utama:
    - Sebelum citra/video dibuka: baris log startup dibuffer di memori sementara
      (tidak membuat folder output sembarangan).
    - Saat sumber pertama dibuka: membuat satu file log sesi di folder sumber,
      menyalin buffer startup satu kali (tanpa duplikasi), lalu melakukan *append*
      untuk setiap entri berikutnya secara *thread-safe*.
    - Saat sumber berpindah ke folder lain: menutup sesi log lama secara rapi
      (tidak memindahkan log lama secara retroaktif) dan memulai file log baru
      di folder sumber baru.
    - Jika aplikasi ditutup sebelum sumber pernah dibuka: dapat menyimpan buffer
      diagnostik ke folder AppData sebagai fallback.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._startup_buffer: list[str] = []
        self._startup_flushed: bool = False
        self._active_log_path: Path | None = None
        self._active_source_dir: Path | None = None
        self._active_source_stem: str | None = None
        self._last_error: str | None = None
        self._written_line_count: int = 0

    @property
    def active_log_path(self) -> Path | None:
        with self._lock:
            return self._active_log_path

    @property
    def last_error(self) -> str | None:
        with self._lock:
            return self._last_error

    @property
    def buffered_count(self) -> int:
        with self._lock:
            return len(self._startup_buffer)

    def append_line(self, formatted_line: str) -> bool:
        """Menambahkan satu baris log secara aman dari thread mana pun."""
        line = formatted_line.rstrip("\r\n")
        with self._lock:
            if self._active_log_path is None:
                # Buffer di memori sementara sebelum sumber dibuka
                if not self._startup_flushed:
                    self._startup_buffer.append(line)
                return True
            return self._write_lines_locked([line])

    def attach_source(
        self,
        source_dir: Path | None,
        source_stem: str | None,
        *,
        timestamp: datetime | None = None,
    ) -> Path | None:
        """Mengikat log sesi otomatis ke folder sumber aktif.

        Jika folder sumber sama dan log sudah aktif untuk stem yang sama,
        pertahankan file log yang sedang berjalan (tidak membuat file baru per operasi).
        """
        with self._lock:
            if source_dir is None:
                self._active_log_path = None
                self._active_source_dir = None
                self._active_source_stem = None
                return None

            target_dir = Path(source_dir)
            stem = source_stem or "HILALONE_session"

            if (
                self._active_log_path is not None
                and self._active_source_dir == target_dir
                and self._active_source_stem == stem
                and self._active_log_path.parent == target_dir
            ):
                return self._active_log_path

            ok, reason = validate_output_directory(target_dir)
            if not ok:
                self._last_error = reason
                self._active_log_path = None
                self._active_source_dir = None
                self._active_source_stem = None
                return None

            filename = build_output_filename(
                stem,
                "HILALONE_Log",
                "log",
                timestamp=timestamp,
                include_timestamp=True,
            )
            log_path = resolve_collision_path(target_dir / filename)
            self._active_log_path = log_path
            self._active_source_dir = target_dir
            self._active_source_stem = stem
            self._last_error = None

            # Flush buffer startup tepat satu kali ke log sumber pertama
            if self._startup_buffer and not self._startup_flushed:
                to_flush = list(self._startup_buffer)
                if self._write_lines_locked(to_flush):
                    self._startup_buffer.clear()
                    self._startup_flushed = True
            return self._active_log_path

    def detach_source(self) -> None:
        """Menutup ikatan log sesi aktif dengan aman tanpa mengubah file yang sudah ditulis."""
        with self._lock:
            self._active_log_path = None
            self._active_source_dir = None
            self._active_source_stem = None

    def flush_startup_fallback(self, fallback_dir: Path) -> Path | None:
        """Menyimpan buffer startup ke folder AppData bila aplikasi ditutup sebelum ada sumber dibuka."""
        with self._lock:
            if self._startup_flushed or not self._startup_buffer:
                return None
            try:
                target_dir = Path(fallback_dir)
                target_dir.mkdir(parents=True, exist_ok=True)
                filename = build_output_filename("HILALONE_startup", "diagnostic", "log")
                out_path = resolve_collision_path(target_dir / filename)
                with out_path.open("a", encoding="utf-8") as fh:
                    for line in self._startup_buffer:
                        fh.write(line + "\n")
                    fh.flush()
                self._startup_buffer.clear()
                self._startup_flushed = True
                return out_path
            except OSError as exc:
                self._last_error = f"Gagal menulis fallback startup log: {exc}"
                return None

    def _write_lines_locked(self, lines: list[str]) -> bool:
        if self._active_log_path is None or not lines:
            return False
        try:
            with self._active_log_path.open("a", encoding="utf-8") as fh:
                for line in lines:
                    fh.write(line + "\n")
                fh.flush()
            self._written_line_count += len(lines)
            return True
        except OSError as exc:
            self._last_error = f"Gagal menulis session log ke '{self._active_log_path}': {exc}"
            return False
