# DESIGN_SYSTEM — Sistem Desain Main Application HILALONE

Mengonsolidasikan sistem desain `src/hilalone/gui/styles.py`, `src/hilalone/gui/icons.py`, dan `docs/UI_UX_AUDIT/DESIGN_SYSTEM.md` menjadi satu acuan utuh untuk seluruh aplikasi HILALONE.

## 1. Token Warna Utama
| Token | Standard Dark | Night Vision Red | Penggunaan |
|---|---|---|---|
| `bg.main` | `#080D19` | `#0D0406` | Latar jendela utama |
| `bg.panel` | `#0E1627` | `#16070A` | Panel kanan, toolbar, console |
| `bg.viewer` | `#050811` | `#090203` | Area kanvas `ImageViewer` |
| `border.hairline` | `#1E2F4D` | `#4A1C22` | Pembatas panel, accordion, separator toolbar (`1px`) |
| `text.primary` | `#E2E8F0` | `#F4CCCC` | Teks utama (kontras > 12:1) |
| `text.secondary` | `#94A3B8` | `#C99292` | Label metadata, status bar (kontras > 5:1) |
| `accent.primary` | `#0284C7` / `#38BDF8` | `#B91C1C` / `#FF6B6B` | Focus ring `2px`, tombol aktif, zoom indicator |
| `cta.primary` | `#059669` | `#991B1B` | `Mulai Pemrosesan Otomatis` (Primary CTA tunggal) |

## 2. Tipografi & Skala
- **Antarmuka**: `Segoe UI`, `9pt` body, `10pt` SemiBold section header, `14pt` Bold brand title.
- **Numerik / Teknis**: `Consolas` / `monospace` untuk resolusi, persentase zoom, koordinat piksel, confidence AHD, dan nilai pengukuran.
- **Spasi**: `4px` / `6px` / `8px` / `12px` konsisten. **Radius**: `4px–6px` seragam. **Border**: `1px` hairline (`2px` khusus `:focus`).

## 3. Aturan Ikon & Tombol
- Satu keluarga **Lucide-style Outline SVG** (`24×24`, `stroke-width="1.8–2"`, tanpa emoji).
- **Icon-only** untuk 13 tombol Viewer Action Toolbar (navigasi, orientasi, negative view, output, toggle panel kanan) — wajib tooltip + `accessibleName` + `accessibleDescription`.
- **Icon + Text** untuk Header Quick Controls (`Night Vision`, `AHD: OFF/ON`, `Histogram`, `Kurva`, `Info`, `Console Log`, `Analisis`) dan Primary CTA (`Mulai Pemrosesan Otomatis`).
