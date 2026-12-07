"""Token warna, tipografi, dan grafik terpusat untuk HILALONE Automated Hilal Processing.

Menjamin 100% konsistensi antara Standard Dark dan Night Vision Red pada:
  * MainWindow, Header/Command Toolbar, Viewer Toolbar, Right Panel, Status Bar
  * Image Information / Property Inspector
  * Histogram & Curves (IMAGE ANALYSIS dock)
  * Seluruh dialog anak — ZERO warna cyan/biru tertinggal saat Night Vision Red aktif.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ThemeTokenSet:
    """Kumpulan token warna semantik untuk satu tema antarmuka HILALONE."""

    name: str
    background: str
    surface: str
    surface_alt: str
    viewer_bg: str
    text_primary: str
    text_secondary: str
    accent: str
    accent_hover: str
    selection: str
    divider: str
    warning: str
    error: str
    success: str
    chart_bg: str
    chart_primary: str
    chart_secondary: str
    chart_fill: str
    chart_grid: str
    chart_axis: str
    chart_marker: str
    chart_curve_point_stroke: str
    chart_curve_point_fill: str
    chart_red: str
    chart_green: str
    chart_blue: str

    @property
    def bg_canvas(self) -> str:
        return self.chart_bg

    @property
    def bg_panel(self) -> str:
        return self.surface

    @property
    def bg_surface(self) -> str:
        return self.surface_alt

    @property
    def text_muted(self) -> str:
        return self.chart_axis

    @property
    def border_subtle(self) -> str:
        return self.divider

    @property
    def border_active(self) -> str:
        return self.accent

    @property
    def accent_subtle(self) -> str:
        return self.selection

    @property
    def status_warning(self) -> str:
        return self.warning


THEME_TOKENS: dict[str, ThemeTokenSet] = {
    "standard_dark": ThemeTokenSet(
        name="standard_dark",
        background="#080D19",
        surface="#0E1627",
        surface_alt="#142038",
        viewer_bg="#050811",
        text_primary="#E2E8F0",
        text_secondary="#94A3B8",
        accent="#38BDF8",
        accent_hover="#0EA5E9",
        selection="#0284C7",
        divider="#1E2F4D",
        warning="#F59E0B",
        error="#F87171",
        success="#34D399",
        chart_bg="#0A1120",
        chart_primary="#38BDF8",
        chart_secondary="#94A3B8",
        chart_fill="#38BDF8",
        chart_grid="#182640",
        chart_axis="#64748B",
        chart_marker="#FACC15",
        chart_curve_point_stroke="#0284C7",
        chart_curve_point_fill="#F8FAFC",
        chart_red="#F87171",
        chart_green="#4ADE80",
        chart_blue="#60A5FA",
    ),
    "night_vision": ThemeTokenSet(
        name="night_vision",
        background="#0D0406",
        surface="#16070A",
        surface_alt="#230B10",
        viewer_bg="#090203",
        text_primary="#F4CCCC",
        text_secondary="#B88282",
        accent="#E05252",
        accent_hover="#FF6B6B",
        selection="#8F1D27",
        divider="#4A1C22",
        warning="#D98A4E",
        error="#FF5555",
        success="#E08B8B",
        chart_bg="#120508",
        chart_primary="#E05252",
        chart_secondary="#A86B6B",
        chart_fill="#B91C1C",
        chart_grid="#2E1015",
        chart_axis="#8F5555",
        chart_marker="#FCA5A5",
        chart_curve_point_stroke="#B91C1C",
        chart_curve_point_fill="#FFD4D4",
        chart_red="#FF6B6B",
        chart_green="#D98A6C",
        chart_blue="#A85A5A",
    ),
}


def get_theme_tokens(night_vision: bool = False) -> ThemeTokenSet:
    """Mengembalikan ThemeTokenSet sesuai status Night Vision Red."""
    return THEME_TOKENS["night_vision"] if night_vision else THEME_TOKENS["standard_dark"]
