"""Layanan terpusat Source-Based Output Directory Manager untuk seluruh modul HILALONE."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import threading
from typing import Callable, Sequence

from hilalone.core.storage.filename_generator import build_output_filename, sanitize_filename_component
from hilalone.core.storage.output_path_resolver import (
    SourceContext,
    resolve_export_path,
    resolve_source_context,
)
from hilalone.core.storage.safe_file_writer import resolve_collision_path, validate_output_directory
from hilalone.core.storage.session_log_manager import SourceSessionLogManager


class SourceDirectoryManager:
    """Pengelola tunggal direktori output berbasis file sumber aktif.

    Aturan inti:
        ``DEFAULT SAVE DIRECTORY = DIRECTORY OF THE ACTIVE SOURCE IMAGE OR VIDEO``

    Seluruh modul (Image Viewer, Snapshot, Histogram, Curves, Metadata Inspector,
    Image Processing, AHD, Quantitative Phase 1–3, Console Log, dan Automatic Session Log)
    wajib menyelesaikan path penyimpanan melalui layanan terpusat ini.
    """

    def __init__(self, *, save_outputs_beside_source: bool = True) -> None:
        self._lock = threading.RLock()
        self._save_outputs_beside_source: bool = bool(save_outputs_beside_source)
        self._context: SourceContext = SourceContext()
        self._manual_batch_directory: Path | None = None
        self._session_log: SourceSessionLogManager = SourceSessionLogManager()
        self._listeners: list[Callable[[SourceContext], None]] = []

    # ------------------------------------------------------------------ Properti & Preferensi
    @property
    def save_outputs_beside_source(self) -> bool:
        with self._lock:
            return self._save_outputs_beside_source

    @save_outputs_beside_source.setter
    def save_outputs_beside_source(self, enabled: bool) -> None:
        with self._lock:
            self._save_outputs_beside_source = bool(enabled)

    @property
    def session_log(self) -> SourceSessionLogManager:
        return self._session_log

    def add_source_changed_listener(self, callback: Callable[[SourceContext], None]) -> None:
        with self._lock:
            if callback not in self._listeners:
                self._listeners.append(callback)

    def remove_source_changed_listener(self, callback: Callable[[SourceContext], None]) -> None:
        with self._lock:
            if callback in self._listeners:
                self._listeners.remove(callback)

    # ------------------------------------------------------------------ Manajemen Active Source
    def set_active_source(self, path: str | Path | None) -> SourceContext:
        """Menetapkan satu file/folder sumber aktif dan memperbarui direktori output default."""
        if path is None:
            self.clear_active_source()
            return self.get_active_context()
        return self.set_active_sources([path])

    def set_active_sources(self, paths: Sequence[str | Path]) -> SourceContext:
        """Menetapkan satu atau banyak file sumber (Single, Video, SER, Multiple Images)."""
        ctx = resolve_source_context(paths)
        with self._lock:
            self._context = ctx
            self._manual_batch_directory = None
            if self._save_outputs_beside_source and ctx.source_directory is not None:
                self._session_log.attach_source(ctx.source_directory, ctx.source_stem)
            else:
                self._session_log.detach_source()
            listeners = list(self._listeners)
        for cb in listeners:
            try:
                cb(ctx)
            except Exception:
                pass
        return ctx

    def switch_active_source(self, path: str | Path | Sequence[str | Path]) -> SourceContext:
        """Berpindah ke sumber baru; menutup sesi log lama secara aman & membuka sesi baru."""
        if isinstance(path, (str, Path)):
            return self.set_active_source(path)
        return self.set_active_sources(path)

    def clear_active_source(self) -> None:
        """Menghapus referensi sumber aktif (mis. saat citra ditutup)."""
        with self._lock:
            self._context = SourceContext()
            self._manual_batch_directory = None
            self._session_log.detach_source()
            listeners = list(self._listeners)
            ctx = self._context
        for cb in listeners:
            try:
                cb(ctx)
            except Exception:
                pass

    def set_manual_batch_directory(self, directory: str | Path | None) -> None:
        """Menyimpan pilihan folder eksplisit pengguna untuk kasus multi-folder lintas drive/root."""
        with self._lock:
            if directory is None:
                self._manual_batch_directory = None
            else:
                self._manual_batch_directory = Path(directory).resolve(strict=False)
                if self._save_outputs_beside_source:
                    self._session_log.attach_source(self._manual_batch_directory, self._context.source_stem)

    # ------------------------------------------------------------------ Query & Resolution
    def get_active_source(self) -> Path | None:
        with self._lock:
            return self._context.primary_source

    def get_active_context(self) -> SourceContext:
        """Mengembalikan snapshot imutabel konteks sumber aktif (aman dikirim ke worker thread)."""
        with self._lock:
            return self._context

    def get_source_directory(self) -> Path | None:
        with self._lock:
            if self._context.source_directory is not None:
                return self._context.source_directory
            return self._manual_batch_directory

    def get_default_output_directory(self, fallback: str | Path | None = None) -> Path:
        """Mengembalikan folder output default (selalu memprioritaskan folder sumber aktif)."""
        with self._lock:
            if self._save_outputs_beside_source:
                if self._context.source_directory is not None:
                    return self._context.source_directory
                if self._manual_batch_directory is not None:
                    return self._manual_batch_directory
        if fallback is not None and str(fallback).strip():
            fb = Path(fallback)
            if fb.exists() and fb.is_dir():
                return fb
        return Path.home()

    def resolve_output_path(
        self,
        filename: str,
        *,
        directory: Path | None = None,
        avoid_collision: bool = True,
    ) -> Path:
        """Menyelesaikan path penuh untuk nama berkas tertentu di folder output aktif."""
        with self._lock:
            out_dir = Path(directory) if directory is not None else self.get_default_output_directory()
            src_paths = self._context.source_paths
        raw = Path(filename)
        clean_stem = sanitize_filename_component(raw.stem, fallback="HILALONE_output")
        clean_name = f"{clean_stem}{raw.suffix}"
        candidate = out_dir / clean_name
        if avoid_collision:
            return resolve_collision_path(candidate, source_paths=src_paths)
        return candidate

    def get_export_path(
        self,
        output_type: str,
        ext: str,
        *,
        source_context: SourceContext | None = None,
        directory: Path | None = None,
        timestamp: datetime | None = None,
        include_timestamp: bool = True,
        avoid_collision: bool = True,
    ) -> Path:
        """Menghasilkan path ekspor terstandarisasi ``<sumber>_<jenis>_<timestamp>.<ext>``.

        Menerima ``source_context`` opsional agar worker latar belakang tetap menyimpan
        ke folder sumber tempat pekerjaan tersebut dimulai.
        """
        with self._lock:
            ctx = source_context if source_context is not None else self._context
            if directory is not None:
                out_dir = Path(directory)
            elif ctx.source_directory is not None and self._save_outputs_beside_source:
                out_dir = ctx.source_directory
            elif self._manual_batch_directory is not None and self._save_outputs_beside_source:
                out_dir = self._manual_batch_directory
            else:
                out_dir = Path.home()
            stem = ctx.source_stem
            src_paths = ctx.source_paths

        return resolve_export_path(
            out_dir,
            stem,
            output_type,
            ext,
            avoid_collision=avoid_collision,
            source_paths=src_paths,
            timestamp=timestamp,
            include_timestamp=include_timestamp,
        )

    def get_session_log_path(self) -> Path | None:
        return self._session_log.active_log_path

    def validate_output_directory(self, path: str | Path | None = None) -> tuple[bool, str]:
        target = Path(path) if path is not None else self.get_default_output_directory()
        return validate_output_directory(target)

    def build_suggested_filename(
        self,
        output_type: str,
        ext: str,
        *,
        timestamp: datetime | None = None,
        include_timestamp: bool = True,
    ) -> str:
        with self._lock:
            stem = self._context.source_stem
        return build_output_filename(
            stem,
            output_type,
            ext,
            timestamp=timestamp,
            include_timestamp=include_timestamp,
        )


_GLOBAL_MANAGER_LOCK = threading.Lock()
_GLOBAL_MANAGER: SourceDirectoryManager | None = None


def get_source_directory_manager() -> SourceDirectoryManager:
    """Mengembalikan instance global ``SourceDirectoryManager`` yang dipakai seluruh modul."""
    global _GLOBAL_MANAGER
    with _GLOBAL_MANAGER_LOCK:
        if _GLOBAL_MANAGER is None:
            _GLOBAL_MANAGER = SourceDirectoryManager()
        return _GLOBAL_MANAGER


def reset_source_directory_manager() -> SourceDirectoryManager:
    """Membuat ulang instance global (khusus untuk isolasi unit test)."""
    global _GLOBAL_MANAGER
    with _GLOBAL_MANAGER_LOCK:
        _GLOBAL_MANAGER = SourceDirectoryManager()
        return _GLOBAL_MANAGER
