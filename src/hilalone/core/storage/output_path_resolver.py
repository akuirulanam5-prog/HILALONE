"""Resolver direktori sumber untuk single image, video, SER, dan multiple images."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import os
from pathlib import Path
from typing import Sequence

from hilalone.core.storage.filename_generator import build_output_filename
from hilalone.core.storage.safe_file_writer import resolve_collision_path


@dataclass(frozen=True)
class SourceContext:
    """Snapshot imutabel identitas sumber aktif dan direktori output terkait.

    Objek ini dirancang untuk diteruskan ke *background worker* agar hasil pekerjaan
    selalu disimpan ke folder sumber saat pekerjaan dimulai, meskipun pengguna
    berpindah ke file lain di GUI selama proses berlangsung.
    """

    source_paths: tuple[Path, ...] = ()
    primary_source: Path | None = None
    source_directory: Path | None = None
    source_stem: str | None = None
    is_multi_folder: bool = False
    needs_user_directory_choice: bool = False
    resolved_at: datetime | None = None

    @property
    def has_source(self) -> bool:
        return self.primary_source is not None or self.source_directory is not None


def _is_too_broad_directory(candidate: Path) -> bool:
    """Mencegah pemilihan otomatis direktori root drive (mis. ``C:\\``) atau root ``Users``."""
    try:
        resolved = candidate.resolve(strict=False)
    except Exception:
        resolved = candidate

    # Root drive (mis. C:\ atau /) memiliki parent == dirinya sendiri
    if resolved.parent == resolved:
        return True

    # Hindari folder C:\Users atau /home secara langsung
    parts = [p.lower().rstrip("\\/") for p in resolved.parts if p.strip("\\/")]
    if len(parts) <= 1:
        return True
    if len(parts) == 2 and parts[1] in {"users", "home"}:
        return True
    return False


def resolve_source_context(paths: Sequence[str | Path]) -> SourceContext:
    """Menentukan ``SourceContext`` dari satu atau banyak path sumber.

    Aturan:
    - Single image / video / SER: gunakan ``parent`` absolut berkas sumber.
    - Multiple images dalam satu folder: gunakan folder bersama tersebut.
    - Multiple images dari beberapa folder berbeda:
        * Cari *common parent directory* yang masuk akal.
        * Jika terlalu luas (mis. ``C:\\`` atau drive berbeda), tandai
          ``needs_user_directory_choice = True`` dan jangan pilih root drive.
    """
    cleaned: list[Path] = []
    for raw in paths:
        if raw is None or not str(raw).strip():
            continue
        p = Path(raw)
        try:
            p = p.resolve(strict=False)
        except Exception:
            p = p.absolute()
        cleaned.append(p)

    if not cleaned:
        return SourceContext(resolved_at=datetime.now())

    primary = cleaned[0]
    parent_dirs: list[Path] = []
    for p in cleaned:
        # Jika input adalah direktori (mis. Open Folder), gunakan direktori tersebut langsung
        d = p if p.is_dir() else p.parent
        parent_dirs.append(d)

    unique_dirs = list(dict.fromkeys(os.path.normcase(str(d)) for d in parent_dirs))
    primary_stem = primary.name if primary.is_dir() else primary.stem

    if len(unique_dirs) == 1:
        return SourceContext(
            source_paths=tuple(cleaned),
            primary_source=primary,
            source_directory=parent_dirs[0],
            source_stem=primary_stem,
            is_multi_folder=False,
            needs_user_directory_choice=False,
            resolved_at=datetime.now(),
        )

    # Multi-folder: coba hitung common parent
    common_dir: Path | None = None
    try:
        common_str = os.path.commonpath([str(d) for d in parent_dirs])
        cand = Path(common_str)
        if not _is_too_broad_directory(cand) and cand.exists() and cand.is_dir():
            common_dir = cand
    except ValueError:
        # Drive berbeda di Windows (mis. C:\ dan D:\)
        common_dir = None

    return SourceContext(
        source_paths=tuple(cleaned),
        primary_source=primary,
        source_directory=common_dir,
        source_stem=primary_stem,
        is_multi_folder=True,
        needs_user_directory_choice=(common_dir is None),
        resolved_at=datetime.now(),
    )


def resolve_export_path(
    directory: Path,
    source_stem: str | None,
    output_type: str,
    ext: str,
    *,
    avoid_collision: bool = True,
    source_paths: Sequence[Path] = (),
    timestamp: datetime | None = None,
    include_timestamp: bool = True,
) -> Path:
    """Menyusun path ekspor lengkap di dalam ``directory`` dengan pencegahan collision."""
    filename = build_output_filename(
        source_stem,
        output_type,
        ext,
        timestamp=timestamp,
        include_timestamp=include_timestamp,
    )
    candidate = Path(directory) / filename
    if avoid_collision:
        return resolve_collision_path(candidate, source_paths=source_paths)
    return candidate
