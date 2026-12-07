# DESIGN_SYSTEM & NIGHT_VISION_AUDIT — HILALONE Automated Hilal Processing

## 1. Sumber Kebenaran Tema Terpusat
Seluruh warna antarmuka dan grafik dikelola pada satu berkas:
- `src/hilalone/gui/theme/main_processing_tokens.py` (`ThemeTokenSet`, `THEME_TOKENS`, `get_theme_tokens(night_vision: bool)`)

## 2. Perbandingan Token Warna Semantik

| Token | Standard Dark | Night Vision Red | Fungsi |
|---|---|---|---|
| `background` | `#080D19` | `#0D0406` | Latar belakang utama jendela |
| `surface` (`bg_panel`) | `#0E1627` | `#16070A` | Panel, dock header, tombol sekunder |
| `surface_alt` (`bg_surface`) | `#142038` | `#230B10` | Hover state & tab aktif |
| `chart_bg` (`bg_canvas`) | `#0A1120` | `#120508` | Kanvas Histogram, Curves, Property Inspector |
| `text_primary` | `#E2E8F0` | `#F4CCCC` | Teks utama & nilai properti |
| `text_secondary` | `#94A3B8` | `#B88282` | Label sekunder & nama properti |
| `accent` | `#38BDF8` | `#E05252` | Aksen aktif, judul panel, kurva utama |
| `selection` (`accent_subtle`) | `#0284C7` | `#8F1D27` | Baris terpilih & kategori aktif |
| `divider` (`border_subtle`) | `#1E2F4D` | `#4A1C22` | Border tipis & handle splitter |

## 3. Audit Akar Masalah Kebocoran Cyan/Biru (SEBELUM vs SESUDAH)
1. **`HistogramCanvas`** (`histogram_window.py`): Sebelumnya membaca `getattr(self.parent(), "_is_night_vision", False)` padahal parent-nya berubah menjadi `canvas_container`, sehingga selalu `False`. **Solusi**: atribut eksplisit `self._is_night_vision` pada `HistogramCanvas` yang disinkronkan langsung oleh `HistogramWindow.set_night_vision()`; kanal RGB pada Night Vision Red dirender dalam 3 gradasi merah + gaya garis (solid/dashed/dotted) sehingga ZERO cyan/blue/green.
2. **`CurveCanvas`** (`curves_window.py`): Sebelumnya memakai hardcoded `#0284c7` untuk border titik kontrol dan `#38bdf8` untuk halo hover. **Solusi**: seluruh elemen kanvas membaca `get_theme_tokens(self._is_night_vision)`.
3. **`ImageInformationDialog`** (`info_dialog.py`): Sebelumnya memakai hardcoded `#38bdf8` dan splitter default Windows (putih). **Solusi**: seluruh tabel, kategori, tombol icon-only, dan splitter menggunakan `get_theme_tokens(self._is_night_vision)`.
4. **`MainWindow._apply_theme_to_widgets()`**: Kini menyinkronkan tema ke `histogram_window`, `curves_window`, `info_dialog`, `quantitative_window`, `preview_layer_button`, `main_splitter`, dan `analysis_dock` setiap kali Night Vision Red diubah.
