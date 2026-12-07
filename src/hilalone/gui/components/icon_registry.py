"""Registry ikon SVG terpusat untuk HILALONE Quantitative Hilal Analysis.

Mengelola ikon Lucide-style outline SVG lokal (``src/hilalone/resources/icons/*.svg``),
mendukung Windows High-DPI, tema Standard Dark & Night Vision Red, multi-state
(Normal / Active / Selected / Disabled), tooltip standar, dan properti aksesibilitas Qt.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QKeySequence, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QAbstractButton, QToolButton


@dataclass(frozen=True)
class ToolIconSpec:
    """Spesifikasi lengkap satu kontrol alat: ikon SVG, nama aksesibel, tooltip, dan shortcut."""

    icon_id: str
    svg_filename: str
    name: str
    description: str
    shortcut: str | None = None

    @property
    def tooltip_text(self) -> str:
        base = f"{self.name} — {self.description}"
        if self.shortcut:
            return f"{base} [{self.shortcut}]"
        return base

    @property
    def status_tip_text(self) -> str:
        return self.tooltip_text


TOOL_ICON_SPECS: dict[str, ToolIconSpec] = {
    # Navigasi & Transformasi Viewer
    "move": ToolIconSpec(
        "move",
        "move.svg",
        "Pan & Inspeksi",
        "Geser tampilan citra dan baca koordinat serta nilai piksel di kursor.",
        "V",
    ),
    "zoom-in": ToolIconSpec(
        "zoom-in",
        "zoom-in.svg",
        "Zoom In",
        "Perbesar tampilan citra untuk memeriksa detail sabit hilal.",
        "Ctrl++",
    ),
    "zoom-out": ToolIconSpec(
        "zoom-out",
        "zoom-out.svg",
        "Zoom Out",
        "Perkecil tampilan citra.",
        "Ctrl+-",
    ),
    "fit-view": ToolIconSpec(
        "fit-view",
        "fit-view.svg",
        "Fit to View",
        "Sesuaikan seluruh bidang citra agar muat penuh di area viewer.",
        "F",
    ),
    "zoom-1to1": ToolIconSpec(
        "zoom-1to1",
        "zoom-1to1.svg",
        "Ukuran Asli (1:1)",
        "Tampilkan citra pada skala piksel asli 100%.",
        "0",
    ),
    "rotate-ccw": ToolIconSpec(
        "rotate-ccw",
        "rotate-ccw.svg",
        "Putar Kiri 90°",
        "Putar tampilan 90° berlawanan arah jarum jam (non-destruktif).",
    ),
    "rotate-cw": ToolIconSpec(
        "rotate-cw",
        "rotate-cw.svg",
        "Putar Kanan 90°",
        "Putar tampilan 90° searah jarum jam (non-destruktif).",
    ),
    "flip-h": ToolIconSpec(
        "flip-h",
        "flip-h.svg",
        "Balik Horizontal",
        "Cerminkan tampilan secara mendatar (non-destruktif).",
    ),
    "flip-v": ToolIconSpec(
        "flip-v",
        "flip-v.svg",
        "Balik Vertikal",
        "Cerminkan tampilan secara tegak (non-destruktif).",
    ),
    "panel-right": ToolIconSpec(
        "panel-right",
        "panel-right.svg",
        "Toggle Panel Analisis",
        "Tampilkan atau sembunyikan panel kanan untuk memperluas ruang viewer.",
    ),
    # Phase 1 — ROI Fotometri
    "polygon-signal": ToolIconSpec(
        "polygon-signal",
        "polygon-signal.svg",
        "Signal Polygon",
        "Buat area seleksi hilal berbentuk poligon (klik kanan atau klik ganda untuk menutup; Esc batal).",
        "P",
    ),
    "rect-signal": ToolIconSpec(
        "rect-signal",
        "rect-signal.svg",
        "Signal Rectangle",
        "Buat area seleksi hilal berbentuk persegi panjang.",
        "R",
    ),
    "rect-sky": ToolIconSpec(
        "rect-sky",
        "rect-sky.svg",
        "Background Sky Rect",
        "Tambahkan area langit pembanding berbentuk persegi panjang (B1, B2, ...).",
        "B",
    ),
    "polygon-sky": ToolIconSpec(
        "polygon-sky",
        "polygon-sky.svg",
        "Background Sky Polygon",
        "Tambahkan area langit pembanding berbentuk poligon bebas.",
    ),
    "auto-sky": ToolIconSpec(
        "auto-sky",
        "auto-sky.svg",
        "Auto Sky Patches",
        "Buat otomatis 2–4 kotak langit di sekitar Signal ROI tanpa menyentuh tepi citra.",
    ),
    "seed-ahd": ToolIconSpec(
        "seed-ahd",
        "seed-ahd.svg",
        "Seed ROI dari AHD",
        "Gunakan kotak deteksi AHD sebagai ROI kerja awal (bukan sebagai mask morfometri).",
    ),
    # Phase 2 — Segmentasi & Centerline
    "brush": ToolIconSpec(
        "brush",
        "brush.svg",
        "Mask Brush",
        "Tambahkan piksel secara manual ke dalam segmentation mask sabit.",
        "M",
    ),
    "eraser": ToolIconSpec(
        "eraser",
        "eraser.svg",
        "Mask Eraser",
        "Hapus piksel noise atau bagian yang tidak termasuk sabit dari mask.",
        "E",
    ),
    "endpoint-a": ToolIconSpec(
        "endpoint-a",
        "endpoint-a.svg",
        "Pilih Ujung A",
        "Tandai posisi ujung tanduk sabit pertama (Endpoint A) secara manual.",
        "1",
    ),
    "endpoint-b": ToolIconSpec(
        "endpoint-b",
        "endpoint-b.svg",
        "Pilih Ujung B",
        "Tandai posisi ujung tanduk sabit kedua (Endpoint B) secara manual.",
        "2",
    ),
    # Overlay Toggles (Phase 1, 2, 3)
    "layers": ToolIconSpec(
        "layers",
        "layers.svg",
        "Tampilkan ROI",
        "Tampilkan atau sembunyikan batas Signal ROI dan Background ROI pada viewer.",
    ),
    "mask": ToolIconSpec(
        "mask",
        "mask.svg",
        "Tampilkan Mask",
        "Tampilkan atau sembunyikan lapisan warna segmentation mask sabit.",
    ),
    "contour": ToolIconSpec(
        "contour",
        "contour.svg",
        "Tampilkan Kontur",
        "Tampilkan atau sembunyikan garis kontur tepi luar mask sabit.",
    ),
    "centerline": ToolIconSpec(
        "centerline",
        "centerline.svg",
        "Tampilkan Centerline",
        "Tampilkan garis tengah (centerline) sabit beserta penanda Ujung A, B, dan centroid.",
    ),
    "cross-section": ToolIconSpec(
        "cross-section",
        "cross-section.svg",
        "Tampilkan Irisan Ketebalan",
        "Tampilkan garis irisan tegak lurus pengukuran ketebalan sepanjang sabit.",
    ),
    "circle-fit": ToolIconSpec(
        "circle-fit",
        "circle-fit.svg",
        "Tampilkan Lingkaran Fitting",
        "Tampilkan lingkaran hasil fitting geometris beserta titik pusat kelengkungannya.",
    ),
    "arc-180": ToolIconSpec(
        "arc-180",
        "arc-180.svg",
        "Tampilkan Referensi 180°",
        "Tampilkan busur pembanding tepat setengah lingkaran (180°) berpusat pada lengkungan.",
    ),
    "sagitta": ToolIconSpec(
        "sagitta",
        "sagitta.svg",
        "Tampilkan Chord & Sagitta",
        "Tampilkan garis tali busur (chord) A–B dan tinggi lengkungan (sagitta).",
    ),
    "heatmap": ToolIconSpec(
        "heatmap",
        "heatmap.svg",
        "Heatmap Kelengkungan κ",
        "Warnai centerline berdasarkan besarnya kelengkungan lokal |κ(s)|.",
    ),
    "ellipse-fit": ToolIconSpec(
        "ellipse-fit",
        "ellipse-fit.svg",
        "Tampilkan Model Elips",
        "Tampilkan elips pembanding hasil ellipse fitting pada centerline.",
    ),
    "tangent": ToolIconSpec(
        "tangent",
        "tangent.svg",
        "Tampilkan Tangen Ujung",
        "Tampilkan vektor garis singgung lokal pada Endpoint A dan Endpoint B.",
    ),
    # Riwayat & Aksi Utama
    "undo": ToolIconSpec(
        "undo",
        "undo.svg",
        "Undo",
        "Batalkan perubahan ROI atau koreksi mask terakhir.",
        "Ctrl+Z",
    ),
    "redo": ToolIconSpec(
        "redo",
        "redo.svg",
        "Redo",
        "Ulangi perubahan ROI atau koreksi mask yang baru dibatalkan.",
        "Ctrl+Y",
    ),
    "reset": ToolIconSpec(
        "reset",
        "reset.svg",
        "Reset ROI",
        "Hapus seluruh Signal dan Background ROI dari workspace (dengan konfirmasi).",
    ),
    "play": ToolIconSpec(
        "play",
        "play.svg",
        "Jalankan Semua (Phase 1–3)",
        "Hitung berurutan Phase 1 (Fotometri), Phase 2 (Morfometri), dan Phase 3 (Geometri).",
        "Ctrl+Return",
    ),
    "download": ToolIconSpec(
        "download",
        "download.svg",
        "Ekspor Paket Lengkap",
        "Simpan seluruh hasil CSV, JSON, Mask PNG, Overlay PNG, dan SVG ke satu folder.",
        "Ctrl+S",
    ),
}

_ICON_CACHE: dict[tuple[str, bool, int], QIcon] = {}


def resolve_icons_dir() -> Path:
    """Menemukan direktori berkas SVG baik pada mode source dev maupun PyInstaller bundle."""
    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        mp = Path(meipass)
        candidates.extend([
            mp / "hilalone" / "resources" / "icons",
            mp / "resources" / "icons",
        ])
    # Relatif terhadap modul ini: src/hilalone/gui/components/icon_registry.py -> src/hilalone/resources/icons
    here = Path(__file__).resolve()
    candidates.append(here.parents[2] / "resources" / "icons")
    for c in candidates:
        if c.is_dir():
            return c
    return candidates[-1]


def get_tool_spec(icon_id: str) -> ToolIconSpec:
    if icon_id not in TOOL_ICON_SPECS:
        raise KeyError(f"Icon ID '{icon_id}' tidak terdaftar di IconRegistry.")
    return TOOL_ICON_SPECS[icon_id]


def _render_svg_pixmap(svg_text: str, color_hex: str, size: int) -> QPixmap:
    """Merender SVG pada resolusi 2× (HiDPI) dengan warna stroke/fill sesuai state."""
    colored = svg_text.replace("currentColor", color_hex)
    renderer = QSvgRenderer(QByteArray(colored.encode("utf-8")))
    dpr = 2
    px = QPixmap(size * dpr, size * dpr)
    px.setDevicePixelRatio(float(dpr))
    px.fill(Qt.GlobalColor.transparent)
    painter = QPainter(px)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    renderer.render(painter, QRectF(0.0, 0.0, float(size), float(size)))
    painter.end()
    return px


def render_svg_qicon(
    icon_id: str,
    *,
    night_vision: bool = False,
    size: int = 18,
) -> QIcon:
    """Menghasilkan QIcon multi-state (Normal, Active, Selected, Disabled) dari berkas SVG lokal."""
    key = (icon_id, bool(night_vision), int(size))
    cached = _ICON_CACHE.get(key)
    if cached is not None:
        return cached

    spec = get_tool_spec(icon_id)
    svg_path = resolve_icons_dir() / spec.svg_filename
    if not svg_path.is_file():
        raise FileNotFoundError(f"Berkas ikon SVG tidak ditemukan: {svg_path}")

    svg_text = svg_path.read_text(encoding="utf-8")
    if night_vision:
        c_normal = "#F4CCCC"
        c_active = "#FFFFFF"
        c_selected = "#FFFFFF"
        c_disabled = "#6E3A40"
    else:
        c_normal = "#CBD5E1"
        c_active = "#38BDF8"
        c_selected = "#FFFFFF"
        c_disabled = "#475569"

    icon = QIcon()
    icon.addPixmap(_render_svg_pixmap(svg_text, c_normal, size), QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(_render_svg_pixmap(svg_text, c_selected, size), QIcon.Mode.Normal, QIcon.State.On)
    icon.addPixmap(_render_svg_pixmap(svg_text, c_active, size), QIcon.Mode.Active, QIcon.State.Off)
    icon.addPixmap(_render_svg_pixmap(svg_text, c_selected, size), QIcon.Mode.Active, QIcon.State.On)
    icon.addPixmap(_render_svg_pixmap(svg_text, c_disabled, size), QIcon.Mode.Disabled, QIcon.State.Off)
    icon.addPixmap(_render_svg_pixmap(svg_text, c_disabled, size), QIcon.Mode.Disabled, QIcon.State.On)

    _ICON_CACHE[key] = icon
    return icon


def clear_icon_cache() -> None:
    _ICON_CACHE.clear()


def apply_tool_button_spec(
    button: QAbstractButton,
    icon_id: str,
    *,
    night_vision: bool = False,
    icon_size: int = 18,
    icon_only: bool = True,
    attach_shortcut: bool = False,
) -> ToolIconSpec:
    """Menerapkan ikon SVG, tooltip standar, statusTip, dan properti aksesibilitas pada tombol Qt."""
    spec = get_tool_spec(icon_id)
    button.setIcon(render_svg_qicon(icon_id, night_vision=night_vision, size=icon_size))
    button.setIconSize(QSize(icon_size, icon_size))
    button.setToolTip(spec.tooltip_text)
    button.setStatusTip(spec.status_tip_text)
    button.setAccessibleName(spec.name)
    button.setAccessibleDescription(spec.description)
    if isinstance(button, QToolButton) and icon_only:
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
    if attach_shortcut and spec.shortcut:
        button.setShortcut(QKeySequence(spec.shortcut))
    return spec
