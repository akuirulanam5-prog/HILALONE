"""Generator dan sanitasi nama berkas hasil HILALONE yang konsisten dan aman untuk Windows."""

from __future__ import annotations

from datetime import datetime
import re

_INVALID_WIN_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')
_MULTI_UNDERSCORE = re.compile(r"_+")
_RESERVED_WIN_NAMES: frozenset[str] = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)


def sanitize_filename_component(name: str, fallback: str = "HILALONE_session") -> str:
    """Membersihkan komponen nama berkas agar bebas dari karakter terlarang Windows."""
    cleaned = _INVALID_WIN_CHARS.sub("_", str(name or "").strip())
    cleaned = _MULTI_UNDERSCORE.sub("_", cleaned)
    cleaned = cleaned.strip(" ._")
    if not cleaned:
        return fallback
    if cleaned.upper() in _RESERVED_WIN_NAMES:
        cleaned = f"{cleaned}_file"
    # Batasi panjang agar path total tetap aman di Windows
    if len(cleaned) > 96:
        cleaned = cleaned[:96].rstrip(" ._")
    return cleaned or fallback


def format_output_timestamp(ts: datetime | None = None) -> str:
    """Memformat timestamp standar ``YYYYMMDD_HHMMSS`` untuk penamaan berkas output."""
    dt = ts if ts is not None else datetime.now()
    return dt.strftime("%Y%m%d_%H%M%S")


def build_output_filename(
    source_stem: str | None,
    output_type: str,
    ext: str,
    *,
    timestamp: datetime | None = None,
    include_timestamp: bool = True,
) -> str:
    """Membangun nama berkas terstandarisasi ``<sumber>_<jenis>_<timestamp>.<ext>``.

    Contoh:
        - ``moon_snapshot_20261207_154500.png``
        - ``moon_histogram_20261207_154500.png``
        - ``moon_histogram_data_20261207_154500.csv``
        - ``moon_processed_20261207_154500.tif``
        - ``moon_AHD_detection_20261207_154500.png``
        - ``moon_phase1_photometry_20261207_154500.csv``
        - ``moon_HILALONE_Log_20261207_154500.log``
    """
    base_stem = sanitize_filename_component(source_stem or "", fallback="HILALONE_session")
    kind = sanitize_filename_component(output_type or "export", fallback="export")
    clean_ext = str(ext or "").strip().lstrip(".")
    clean_ext = _INVALID_WIN_CHARS.sub("", clean_ext)

    parts = [base_stem, kind]
    if include_timestamp:
        parts.append(format_output_timestamp(timestamp))
    stem_full = "_".join(p for p in parts if p)
    return f"{stem_full}.{clean_ext}" if clean_ext else stem_full
