# TOOLTIP_CATALOG — Katalog Tooltip & Status Tip Standar

Seluruh tombol ikon pada **HILALONE Quantitative Hilal Analysis** mengikuti pola native Qt:
`NAMA ALAT — Penjelasan singkat fungsi. [Shortcut]`
dikelola terpusat melalui `src/hilalone/gui/components/icon_registry.py` (`TOOL_ICON_SPECS`).

| Icon ID | Nama Aksesibel | Tooltip Lengkap | Shortcut |
|---|---|---|---|
| `move` | Pan & Inspeksi | `Pan & Inspeksi — Geser tampilan citra dan baca koordinat serta nilai piksel di kursor. [V]` | `V` |
| `zoom-in` | Zoom In | `Zoom In — Perbesar tampilan citra untuk memeriksa detail sabit hilal. [Ctrl++]` | `Ctrl++` |
| `zoom-out` | Zoom Out | `Zoom Out — Perkecil tampilan citra. [Ctrl+-]` | `Ctrl+-` |
| `fit-view` | Fit to View | `Fit to View — Sesuaikan seluruh bidang citra agar muat penuh di area viewer. [F]` | `F` |
| `zoom-1to1` | Ukuran Asli (1:1) | `Ukuran Asli (1:1) — Tampilkan citra pada skala piksel asli 100%. [0]` | `0` |
| `rotate-ccw` | Putar Kiri 90° | `Putar Kiri 90° — Putar tampilan 90° berlawanan arah jarum jam (non-destruktif).` | — |
| `rotate-cw` | Putar Kanan 90° | `Putar Kanan 90° — Putar tampilan 90° searah jarum jam (non-destruktif).` | — |
| `flip-h` | Balik Horizontal | `Balik Horizontal — Cerminkan tampilan secara mendatar (non-destruktif).` | — |
| `flip-v` | Balik Vertikal | `Balik Vertikal — Cerminkan tampilan secara tegak (non-destruktif).` | — |
| `panel-right` | Toggle Panel Analisis | `Toggle Panel Analisis — Tampilkan atau sembunyikan panel kanan untuk memperluas ruang viewer.` | — |
| `polygon-signal` | Signal Polygon | `Signal Polygon — Buat area seleksi hilal berbentuk poligon (klik kanan atau klik ganda untuk menutup; Esc batal). [P]` | `P` |
| `rect-signal` | Signal Rectangle | `Signal Rectangle — Buat area seleksi hilal berbentuk persegi panjang. [R]` | `R` |
| `rect-sky` | Background Sky Rect | `Background Sky Rect — Tambahkan area langit pembanding berbentuk persegi panjang (B1, B2, ...). [B]` | `B` |
| `polygon-sky` | Background Sky Polygon | `Background Sky Polygon — Tambahkan area langit pembanding berbentuk poligon bebas.` | — |
| `auto-sky` | Auto Sky Patches | `Auto Sky Patches — Buat otomatis 2–4 kotak langit di sekitar Signal ROI tanpa menyentuh tepi citra.` | — |
| `seed-ahd` | Seed ROI dari AHD | `Seed ROI dari AHD — Gunakan kotak deteksi AHD sebagai ROI kerja awal (bukan sebagai mask morfometri).` | — |
| `brush` | Mask Brush | `Mask Brush — Tambahkan piksel secara manual ke dalam segmentation mask sabit. [M]` | `M` |
| `eraser` | Mask Eraser | `Mask Eraser — Hapus piksel noise atau bagian yang tidak termasuk sabit dari mask. [E]` | `E` |
| `endpoint-a` | Pilih Ujung A | `Pilih Ujung A — Tandai posisi ujung tanduk sabit pertama (Endpoint A) secara manual. [1]` | `1` |
| `endpoint-b` | Pilih Ujung B | `Pilih Ujung B — Tandai posisi ujung tanduk sabit kedua (Endpoint B) secara manual. [2]` | `2` |
| `undo` | Undo | `Undo — Batalkan perubahan ROI atau koreksi mask terakhir. [Ctrl+Z]` | `Ctrl+Z` |
| `redo` | Redo | `Redo — Ulangi perubahan ROI atau koreksi mask yang baru dibatalkan. [Ctrl+Y]` | `Ctrl+Y` |
| `reset` | Reset ROI | `Reset ROI — Hapus seluruh Signal dan Background ROI dari workspace (dengan konfirmasi).` | — |
| `play` | Jalankan Semua (Phase 1–3) | `Jalankan Semua (Phase 1–3) — Hitung berurutan Phase 1 (Fotometri), Phase 2 (Morfometri), dan Phase 3 (Geometri). [Ctrl+Return]` | `Ctrl+Return` |
| `download` | Ekspor Paket Lengkap | `Ekspor Paket Lengkap — Simpan seluruh hasil CSV, JSON, Mask PNG, Overlay PNG, dan SVG ke satu folder. [Ctrl+S]` | `Ctrl+S` |
| `layers` .. `tangent` | 11 Overlay Toggles | Masing-masing menjelaskan lapisan overlay spesifik (`ROI`, `Mask`, `Kontur`, `Centerline`, `Irisan Ketebalan`, `Lingkaran Fitting`, `Referensi 180°`, `Chord & Sagitta`, `Heatmap κ`, `Model Elips`, `Tangen Ujung`). | — |
