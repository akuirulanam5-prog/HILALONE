"""Pemformat pesan teks, HTML berwarna, dan serialisasi JSONL untuk HILALONE Scientific Processing Log V2.

Memisahkan representasi tampilan secara tegas untuk tiga tingkat kedalaman:
  * NORMAL  : ``[HH:MM:SS] [SEVERITY] [CATEGORY] Pesan ringkas`` (tanpa metadata teknis / Run ID).
  * VERBOSE : ``[HH:MM:SS.mmm] [SEVERITY] [CATEGORY] Pesan`` + rincian ilmiah & operasional terindentasi.
  * DEBUG   : ``[HH:MM:SS.mmm] [SEVERITY] [CATEGORY] Pesan`` + seluruh metadata teknis, koordinat,
              thread/caller, Run ID, serta traceback saat galat.
"""

from __future__ import annotations

import html
import json
import re
from typing import Any

from hilalone.core.logging.log_event import (
    LogEvent,
    LogEventType,
    LogLevel,
    LogVerbosity,
    format_details_kv,
    get_log_color,
    is_semibold_level,
)

# Pola sanitasi untuk mencegah bocornya token/password/credential ke dalam log
_SENSITIVE_KEY_RE = re.compile(
    r"(password|passwd|secret|token|api_key|apikey|credential|authorization)",
    re.IGNORECASE,
)

# Kunci metadata internal yang hanya boleh tampil pada level DEBUG (tidak pernah di NORMAL/VERBOSE)
_DEBUG_ONLY_DETAIL_KEYS: frozenset[str] = frozenset({
    "traceback",
    "run_id",
    "session_id",
    "revision",
    "revision_id",
    "frame_index",
    "cache_key",
    "model_fingerprint",
    "source_shape",
    "source_dtype",
    "source_min",
    "source_max",
    "channel_means",
    "channel_order",
    "padding",
    "scale_ratio",
    "supporting_views",
    "nms_suppressed_count",
    "diagnostic_candidates",
    "diagnostic_conf_floor",
    "thread_id",
    "thread_name",
    "caller",
    "raw_model_xyxy",
    "rotated_xyxy",
    "was_clipped",
    "array_is_contiguous",
    "eff_scale_xy",
    "preprocessing_mode",
    "input_strategy",
    "model_path",
})


def format_id_decimal(value: float | int, decimals: int = 2, *, strip_trailing_zeros: bool = False) -> str:
    """Memformat angka desimal dengan locale Indonesia (koma desimal, titik ribuan)."""
    num = float(value)
    formatted = f"{num:,.{max(0, int(decimals))}f}"
    # Tukar separator US (',' ribuan, '.' desimal) -> ID ('.' ribuan, ',' desimal)
    formatted = formatted.replace(",", "_").replace(".", ",").replace("_", ".")
    if strip_trailing_zeros and "," in formatted:
        formatted = formatted.rstrip("0").rstrip(",")
    return formatted


def format_confidence_pct(confidence: float, *, decimals: int = 2, strip_trailing_zeros: bool = False) -> str:
    """Mengonversi confidence model (0..1) menjadi persentase berformat Indonesia, mis. ``27,34%``."""
    return f"{format_id_decimal(float(confidence) * 100.0, decimals=decimals, strip_trailing_zeros=strip_trailing_zeros)}%"


def sanitize_details(details: dict[str, Any] | None) -> dict[str, Any]:
    """Menyaring key sensitif (token/password/credential) dan nilai kosong dari detail log."""
    if not details:
        return {}
    cleaned: dict[str, Any] = {}
    for k, v in details.items():
        if v is None:
            continue
        key_str = str(k)
        if _SENSITIVE_KEY_RE.search(key_str):
            cleaned[key_str] = "[REDACTED]"
            continue
        if isinstance(v, dict):
            cleaned[key_str] = sanitize_details(v)
        elif isinstance(v, (list, tuple, set)):
            cleaned[key_str] = [
                sanitize_details(x) if isinstance(x, dict) else x
                for x in v
            ]
        elif isinstance(v, (str, int, float, bool)):
            cleaned[key_str] = v
        else:
            cleaned[key_str] = str(v)
    return cleaned


def _strip_run_id_rows(raw_block: str) -> str:
    """Menyembunyikan baris Run ID / Session ID dari blok ringkasan pada tampilan NORMAL/VERBOSE."""
    out_lines: list[str] = []
    for line in raw_block.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("Run ID") and " : " in stripped:
            continue
        if stripped.startswith("Session ID") and " : " in stripped:
            continue
        out_lines.append(line)
    return "\n".join(out_lines)


def _short_timestamp(ts: str) -> str:
    """Mengembalikan timestamp 24 jam ``HH:MM:SS`` dari ``HH:MM:SS.mmm`` untuk mode NORMAL."""
    if "." in ts:
        return ts.split(".", 1)[0]
    return ts[:8]


def _format_traceback_preview(tb_str: str, max_lines: int = 12) -> list[str]:
    """Memotong traceback agar aman untuk Console DEBUG tanpa meluapkan memori UI."""
    lines = [ln.rstrip() for ln in str(tb_str).splitlines() if ln.strip()]
    if len(lines) > max_lines:
        lines = lines[: max_lines - 1] + [f"... ({len(lines) - (max_lines - 1)} baris traceback lainnya di diagnostic_latest.log)"]
    return lines


def format_console_line(
    event: LogEvent,
    *,
    verbosity: LogVerbosity | None = None,
) -> str:
    """Memformat satu LogEvent untuk tampilan Console GUI sesuai tingkat Detail (NORMAL/VERBOSE/DEBUG).

    Jika ``verbosity is None``, mempertahankan format kompatibel lama (``event.format_line()``)
    untuk pemanggil/tes lama yang tidak mengirimkan verbosity.
    """
    if verbosity is None:
        return event.format_line(use_iso_timestamp=False)

    # 1. Blok ringkasan terformat khusus (mis. PROCESSING SUMMARY / OUTPUT SAVE SUMMARY)
    if event.raw_block is not None:
        if verbosity in (LogVerbosity.NORMAL, LogVerbosity.VERBOSE):
            return _strip_run_id_rows(event.raw_block)
        return event.raw_block

    # 2. Judul section
    if event.level == LogLevel.SECTION or event.event_type == LogEventType.SECTION:
        title = event.message.strip().strip("=").strip()
        return f"=== {title.upper()} ==="

    lvl_str = event.level.value
    cat_str = event.effective_category

    # 3. Mode NORMAL — sangat ringkas, timestamp HH:MM:SS, tanpa technical metadata & tanpa Run ID
    if verbosity == LogVerbosity.NORMAL:
        ts_short = _short_timestamp(event.timestamp)
        base = f"[{ts_short}] [{lvl_str}] [{cat_str}] {event.message}"
        det_txt = event.detail_text.strip()
        if det_txt and det_txt not in event.message:
            return f"{base} | {det_txt}"
        return base

    # 4. Mode VERBOSE — timestamp HH:MM:SS.mmm + detail operasional & verbose_lines terindentasi
    if verbosity == LogVerbosity.VERBOSE:
        base = f"[{event.timestamp}] [{lvl_str}] [{cat_str}] {event.message}"
        det_txt = event.detail_text.strip()
        lines: list[str] = []
        if det_txt and det_txt not in event.message:
            lines.append(f"{base} | {det_txt}")
        else:
            # Jika tidak ada verbose_lines khusus, tampilkan detail non-debug secara ringkas
            if not event.verbose_lines and event.details:
                filtered_details = {
                    k: v for k, v in event.details.items() if k not in _DEBUG_ONLY_DETAIL_KEYS
                }
                kv = format_details_kv(filtered_details)
                if kv:
                    lines.append(f"{base} | {kv}")
                else:
                    lines.append(base)
            else:
                lines.append(base)

        for vline in event.verbose_lines:
            clean_v = str(vline).strip()
            if clean_v:
                lines.append(f"    • {clean_v}")
        return "\n".join(lines)

    # 5. Mode DEBUG — timestamp HH:MM:SS.mmm + verbose_lines + debug_lines + metadata teknis + sys/traceback
    base = f"[{event.timestamp}] [{lvl_str}] [{cat_str}] {event.message}"
    det_txt = event.detail_text.strip()
    kv_all = format_details_kv(event.details)
    if det_txt and det_txt not in event.message:
        header = f"{base} | {det_txt}"
    else:
        header = base

    lines = [header]
    for vline in event.verbose_lines:
        clean_v = str(vline).strip()
        if clean_v:
            lines.append(f"    • {clean_v}")
    for dline in event.debug_lines:
        clean_d = str(dline).strip()
        if clean_d:
            lines.append(f"    [DEBUG] {clean_d}")
    if kv_all and not event.debug_lines:
        lines.append(f"    [META] {kv_all}")

    sys_parts: list[str] = []
    if event.run_id:
        sys_parts.append(f"run={event.run_id}")
    if event.module and event.module != cat_str:
        sys_parts.append(f"mod={event.module}")
    if event.thread_id:
        t_label = f"{event.thread_name}({event.thread_id})" if event.thread_name else str(event.thread_id)
        sys_parts.append(f"thread={t_label}")
    if event.caller_info:
        sys_parts.append(f"src={event.caller_info}")
    if sys_parts:
        lines.append(f"    [SYS] {' | '.join(sys_parts)}")

    tb_val = event.details.get("traceback") if event.details else None
    if tb_val:
        for tb_line in _format_traceback_preview(str(tb_val)):
            lines.append(f"    [TRACE] {tb_line}")

    return "\n".join(lines)


def format_persistent_line(event: LogEvent) -> str:
    """Memformat satu LogEvent untuk berkas ``.log`` permanen (timestamp ISO 8601 + timezone)."""
    if event.raw_block is not None:
        return event.raw_block
    if event.level == LogLevel.SECTION or event.event_type == LogEventType.SECTION:
        title = event.message.strip().strip("=").strip()
        return f"[{event.iso_timestamp}] [SECTION] [{event.module}] === {title.upper()} ==="
    return event.format_line(use_iso_timestamp=True)


def format_jsonl_line(event: LogEvent) -> str:
    """Mengubah LogEvent menjadi satu baris JSON valid (JSON Lines) tanpa karakter baris baru di tengah."""
    payload = event.to_jsonl_dict()
    payload["details"] = sanitize_details(payload.get("details"))
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def format_html_line(
    event: LogEvent,
    *,
    night_vision: bool = False,
    verbosity: LogVerbosity | None = None,
) -> str:
    """Memformat LogEvent menjadi blok HTML berwarna semantik untuk Console GUI."""
    color = get_log_color(event.level, night_vision=night_vision)
    weight = "600" if is_semibold_level(event.level) else "400"
    line_text = format_console_line(event, verbosity=verbosity)
    escaped = html.escape(line_text)
    return (
        f'<span style="color:{color}; font-weight:{weight}; '
        f'white-space:pre-wrap;">{escaped}</span>'
    )
