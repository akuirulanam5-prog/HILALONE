"""Utilitas penulisan berkas aman, validasi izin direktori, dan pencegahan collision/overwrite."""

from __future__ import annotations

import errno
import os
from pathlib import Path
import tempfile
from typing import Iterable


class StorageError(RuntimeError):
    """Galat dasar operasi penyimpanan berkas HILALONE."""


class StoragePermissionError(StorageError):
    """Galat ketika direktori tujuan tidak dapat ditulisi atau tidak tersedia."""


class StorageWriteError(StorageError):
    """Galat ketika penulisan atomik gagal (disk penuh, berkas terkunci, dsb.)."""


def _norm_path_key(path: Path) -> str:
    try:
        resolved = path.resolve(strict=False)
    except Exception:
        resolved = path
    return os.path.normcase(str(resolved))


def is_source_file_path(target_path: Path, source_paths: Iterable[Path] = ()) -> bool:
    """Memeriksa apakah ``target_path`` menunjuk ke salah satu berkas sumber asli."""
    target_key = _norm_path_key(target_path)
    for src in source_paths:
        if _norm_path_key(Path(src)) == target_key:
            return True
    return False


def validate_output_directory(path: str | Path) -> tuple[bool, str]:
    """Memvalidasi apakah direktori tujuan ada dan benar-benar dapat ditulisi.

    Melakukan uji pembuatan & penghapusan berkas sementara kecil secara langsung
    agar mendeteksi folder read-only, drive eksternal terputus, network path mati,
    atau izin Windows yang dibatasi.
    """
    if not path or not str(path).strip():
        return False, "Path direktori penyimpanan kosong atau tidak valid."

    try:
        target = Path(path)
    except Exception as exc:
        return False, f"Path direktori tidak valid: {exc}"

    try:
        if not target.exists():
            return False, f"Folder tujuan tidak ditemukan atau drive terputus: {target}"
        if not target.is_dir():
            return False, f"Path tujuan bukan merupakan folder: {target}"
    except OSError as exc:
        return False, f"Folder tujuan tidak dapat diakses ({target}): {exc}"

    probe_path: Path | None = None
    try:
        fd, raw_name = tempfile.mkstemp(prefix=".hilalone_probe_", suffix=".tmp", dir=str(target))
        probe_path = Path(raw_name)
        os.write(fd, b"ok")
        os.close(fd)
        probe_path.unlink(missing_ok=True)
        return True, ""
    except PermissionError:
        return False, f"Folder tujuan bersifat hanya-baca (izin ditolak): {target}"
    except OSError as exc:
        if exc.errno == errno.ENOSPC:
            return False, f"Ruang penyimpanan (disk) penuh pada: {target}"
        return False, f"Folder tujuan tidak dapat ditulisi ({target}): {exc}"
    finally:
        if probe_path is not None:
            try:
                probe_path.unlink(missing_ok=True)
            except OSError:
                pass


def resolve_collision_path(
    target_path: str | Path,
    *,
    source_paths: Iterable[Path] = (),
    max_attempts: int = 9999,
) -> Path:
    """Menjamin path output unik tanpa menimpa berkas yang sudah ada maupun berkas sumber.

    Bila ``foo.png`` sudah ada (atau merupakan berkas sumber), menghasilkan
    ``foo_001.png``, ``foo_002.png``, dan seterusnya.
    """
    candidate = Path(target_path)
    src_tuple = tuple(Path(p) for p in source_paths)
    if not candidate.exists() and not is_source_file_path(candidate, src_tuple):
        return candidate

    parent = candidate.parent
    stem = candidate.stem
    suffix = candidate.suffix
    for idx in range(1, max_attempts + 1):
        alt = parent / f"{stem}_{idx:03d}{suffix}"
        if not alt.exists() and not is_source_file_path(alt, src_tuple):
            return alt

    raise StorageWriteError(
        f"Tidak dapat menemukan nama berkas unik di folder '{parent}' setelah {max_attempts} percobaan."
    )


def atomic_write_bytes(
    target_path: str | Path,
    data: bytes,
    *,
    allow_overwrite: bool = False,
    source_paths: Iterable[Path] = (),
) -> Path:
    """Menulis data biner secara atomik (tulis temp di folder yang sama → verifikasi → replace).

    Menjamin berkas sumber asli tidak pernah ditimpa, dan tidak ada berkas hasil
    parsial/korup bila terjadi gangguan di tengah penulisan.
    """
    target = Path(target_path)
    src_tuple = tuple(Path(p) for p in source_paths)

    if is_source_file_path(target, src_tuple):
        if allow_overwrite:
            raise StoragePermissionError(
                f"Operasi ditolak: berkas sumber asli '{target.name}' tidak boleh ditimpa."
            )
        target = resolve_collision_path(target, source_paths=src_tuple)
    elif not allow_overwrite and target.exists():
        target = resolve_collision_path(target, source_paths=src_tuple)

    ok, reason = validate_output_directory(target.parent)
    if not ok:
        raise StoragePermissionError(reason)

    tmp_path: Path | None = None
    try:
        fd, raw_tmp = tempfile.mkstemp(prefix=f".{target.stem}_", suffix=".tmp", dir=str(target.parent))
        tmp_path = Path(raw_tmp)
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if tmp_path.stat().st_size != len(data):
            raise StorageWriteError(f"Verifikasi ukuran gagal saat menulis berkas sementara '{tmp_path.name}'.")
        os.replace(tmp_path, target)
        tmp_path = None
        return target
    except StorageError:
        raise
    except PermissionError as exc:
        raise StoragePermissionError(f"Izin ditolak atau berkas sedang digunakan aplikasi lain: {target}") from exc
    except OSError as exc:
        if exc.errno == errno.ENOSPC:
            raise StorageWriteError(f"Disk penuh saat menyimpan ke '{target}'.") from exc
        raise StorageWriteError(f"Gagal menyimpan berkas '{target.name}': {exc}") from exc
    finally:
        if tmp_path is not None:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass


def atomic_write_text(
    target_path: str | Path,
    text: str,
    *,
    encoding: str = "utf-8",
    allow_overwrite: bool = False,
    source_paths: Iterable[Path] = (),
) -> Path:
    """Menulis teks UTF-8 secara atomik menggunakan ``atomic_write_bytes``."""
    return atomic_write_bytes(
        target_path,
        text.encode(encoding),
        allow_overwrite=allow_overwrite,
        source_paths=source_paths,
    )
