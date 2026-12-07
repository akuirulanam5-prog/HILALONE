# DESIGN_SYSTEM — Panduan Desain UI HILALONE Quantitative Suite

Dokumen ini merupakan acuan resmi desain antarmuka untuk **HILALONE Quantitative Hilal Analysis (Phase 1–3)** dan pengembangan UI HILALONE berikutnya.

## 1. Identitas Visual
- **Karakter**: Scientific, Astronomical, Technical, Precise, Minimal-yet-Informative.
- **Platform**: Windows Desktop (`PySide6` / Qt Widgets, High-DPI aware).
- **Larangan Design Slop**: Tidak ada gradient dekoratif, tidak ada shadow pada kartu statis, tidak ada `border >= 2px` pada kontainer rounded (kecuali *focus ring* / *active tool*), tidak ada emoji sebagai ikon.

## 2. Token Warna Semantik

| Token | Standard Dark | Night Vision Red | Peran |
|---|---|---|---|
| `bg.canvas` | `#090E1A` | `#100507` | Latar belakang canvas citra |
| `bg.window` | `#0B1220` | `#120608` | Latar jendela utama |
| `bg.surface` | `#0F192D` | `#1A080B` | Permukaan panel & tabel |
| `bg.elevated` | `#14223B` | `#240C10` | Toolbar, header tabel, tombol idle |
| `border.hairline` | `#1E3150` | `#4D1E23` | Garis pemisah `1px` konsisten |
| `text.primary` | `#E2E8F0` | `#F4CCCC` | Teks utama (kontras > 10:1) |
| `text.secondary` | `#94A3B8` | `#C99292` | Label sekunder & unit (kontras ≥ 4.8:1) |
| `accent.primary` | `#0284C7` / `#38BDF8` | `#B91C1C` / `#FF6B6B` | Alat aktif, fokus keyboard, highlight |
| `action.run` | `#059669` | `#991B1B` | Primary CTA tunggal (`Jalankan Semua`) |
| `status.valid` | `#4ADE80` | `#FCA5A5` | Status selesai / valid (selalu disertai teks) |
| `status.warning` | `#F59E0B` | `#FDBA74` | Status Stale / Display Domain / peringatan |
| `status.error` | `#F87171` | `#FF5555` | Unreliable / Indeterminate / galat |

## 3. Tipografi & Format Angka
- **UI Font**: `Segoe UI`, `9pt` (body/tabel), `8.5pt` (label sekunder/unit), `10pt` SemiBold (judul bagian).
- **Numeric / Tabular Font**: `Consolas` / `Cascadia Mono`, `9pt`–`11pt` untuk nilai pengukuran, koordinat, dan angka tabel agar digit sejajar vertikal.
- **Presisi Ringkasan**: 3–4 angka signifikan pada ringkasan UI; nilai presisi penuh (`float64`) tetap dipertahankan pada JSON/CSV ekspor.
- **Not Available**: Selalu ditulis eksplisit `Not Available` / `N/A` dengan alasan; dilarang mengganti dengan `0`.

## 4. Spasi & Radius
- **Skala spasi**: `4px` (antar tombol grup), `6px` (antar kontrol), `8px` (margin panel & antar seksi).
- **Radius seragam**: `4px` untuk input/tombol/strip; tidak ada pill acak atau radius berbeda-beda.
- **Border**: `1px solid` hairline; `2px` hanya untuk indikator *keyboard focus* (`:focus`).

## 5. Aturan Ikon & Tombol
- **Icon Family**: Lucide-style Outline SVG (`24×24`, `stroke-width="1.8"`, `round` cap/join) tersimpan lokal di `src/hilalone/resources/icons/`.
- **Ukuran**: `18×18 px` di dalam tombol `30×30 px` pada toolbar atas; `16×16 px` pada tombol overlay/sekunder.
- **State wajib**: `Normal`, `Hover`, `Checked/Active`, `Disabled`, dan `Focus`.
- **Tooltip wajib**: `NAMA ALAT — Penjelasan singkat fungsi. [Shortcut]` + `accessibleName` & `accessibleDescription`.

## 6. Aturan Grafik Ilmiah
- Wajib memiliki judul, label sumbu X & Y beserta satuan, legenda jelas di luar area kurva utama, grid halus, dan **hover tooltip** koordinat/nilai presisi.
- Gunakan perbedaan gaya garis (solid vs putus-putus) selain warna agar tetap terbaca pada *Night Vision Red* dan pengguna buta warna.
