# ICON_BUTTON_AUDIT — Klasifikasi & Pemetaan Ikon Tombol

Prinsip: **ICON FOR TOOLS. TEXT FOR PRIMARY ACTIONS. TOOLTIP FOR EXPLANATION.**
Seluruh ikon memakai satu keluarga **Lucide-style Outline SVG (24×24, `stroke-width="1.8"`)** tanpa emoji, disimpan di `src/hilalone/resources/icons/` dan dikelola lewat `src/hilalone/gui/components/icon_registry.py`.

| Component | Current Label | Category | Proposed Icon (SVG ID) | Tooltip (`NAMA — Penjelasan`) | Shortcut | Active State | Tested |
|---|---|---|---|---|---|---|---|
| Tool Pan/Inspect | `Pan/Inspect` | A. ICON ONLY | `move` | `Pan & Inspeksi — Geser tampilan citra dan baca nilai piksel di kursor.` | `V` | Checkable accent | PASS |
| Tool Signal Polygon | `Hilal Poly` | A. ICON ONLY | `polygon-signal` | `Signal Polygon — Gambar batas area hilal berbentuk poligon (klik kanan untuk menutup).` | `P` | Checkable accent | PASS |
| Tool Signal Rect | `Hilal Rect` | A. ICON ONLY | `rect-signal` | `Signal Rectangle — Gambar batas area hilal berbentuk persegi panjang.` | `R` | Checkable accent | PASS |
| Tool Sky Rect | `+ Sky Rect` | A. ICON ONLY | `rect-sky` | `Background Sky Rect — Tambahkan area langit pembanding berbentuk persegi panjang.` | `B` | Checkable accent | PASS |
| Tool Sky Poly | `+ Sky Poly` | A. ICON ONLY | `polygon-sky` | `Background Sky Polygon — Tambahkan area langit pembanding berbentuk poligon.` | — | Checkable accent | PASS |
| Tool Mask Brush | `Mask Brush` | A. ICON ONLY | `brush` | `Mask Brush — Tambahkan piksel secara manual ke segmentation mask sabit.` | `M` | Checkable accent | PASS |
| Tool Mask Eraser | `Eraser` | A. ICON ONLY | `eraser` | `Mask Eraser — Hapus piksel noise atau tepi dari segmentation mask.` | `E` | Checkable accent | PASS |
| Tool Endpoint A | `Ujung A` | A. ICON ONLY | `endpoint-a` | `Pilih Ujung A — Tandai ujung tanduk sabit pertama secara manual pada canvas.` | `1` | Checkable accent | PASS |
| Tool Endpoint B | `Ujung B` | A. ICON ONLY | `endpoint-b` | `Pilih Ujung B — Tandai ujung tanduk sabit kedua secara manual pada canvas.` | `2` | Checkable accent | PASS |
| Zoom In | `Zoom +` | A. ICON ONLY | `zoom-in` | `Zoom In — Perbesar tampilan citra untuk memeriksa detail sabit.` | `Ctrl++` | Hover/Pressed | PASS |
| Zoom Out | `Zoom -` | A. ICON ONLY | `zoom-out` | `Zoom Out — Perkecil tampilan citra.` | `Ctrl+-` | Hover/Pressed | PASS |
| Fit to View | `Fit` | A. ICON ONLY | `fit-view` | `Fit to View — Sesuaikan seluruh citra ke dalam area viewer.` | `F` | Hover/Pressed | PASS |
| Original 1:1 | `1:1` | A. ICON ONLY | `zoom-1to1` | `Ukuran Asli (1:1) — Tampilkan citra pada skala piksel 100%.` | `0` | Hover/Pressed | PASS |
| Rotate CCW | `Rot CCW` | A. ICON ONLY | `rotate-ccw` | `Putar Kiri 90° — Putar tampilan citra berlawanan arah jarum jam (non-destruktif).` | — | Hover/Pressed | PASS |
| Rotate CW | `Rot CW` | A. ICON ONLY | `rotate-cw` | `Putar Kanan 90° — Putar tampilan citra searah jarum jam (non-destruktif).` | — | Hover/Pressed | PASS |
| Flip Horizontal | `Flip H` | A. ICON ONLY | `flip-h` | `Balik Horizontal — Cerminkan tampilan secara mendatar (non-destruktif).` | — | Checkable accent | PASS |
| Flip Vertical | `Flip V` | A. ICON ONLY | `flip-v` | `Balik Vertikal — Cerminkan tampilan secara tegak (non-destruktif).` | — | Checkable accent | PASS |
| Undo | `Undo ROI` | A. ICON ONLY | `undo` | `Undo — Batalkan perubahan ROI atau mask terakhir.` | `Ctrl+Z` | Hover/Disabled | PASS |
| Redo | `Redo ROI` | A. ICON ONLY | `redo` | `Redo — Ulangi perubahan ROI atau mask yang dibatalkan.` | `Ctrl+Y` | Hover/Disabled | PASS |
| Reset ROI | `Reset ROI` | A. ICON ONLY *(dengan konfirmasi)* | `reset` | `Reset ROI — Hapus seluruh Signal dan Background ROI (dengan konfirmasi).` | — | Hover/Pressed | PASS |
| Auto Sky Patches | `Auto Sky Patches (B1–B4)` | B. ICON + TEXT | `auto-sky` | `Auto Sky Patches — Buat otomatis 2–4 kotak langit di sekitar Signal ROI.` | — | Hover/Pressed | PASS |
| Seed ROI dari AHD | `Seed ROI dari AHD` | B. ICON + TEXT | `seed-ahd` | `Seed ROI dari AHD — Gunakan kotak deteksi AHD sebagai ROI kerja awal (bukan mask morfometri).` | — | Enabled/Disabled | PASS |
| Jalankan Semua | `Jalankan Semua (Phase 1+2+3)` | B. ICON + TEXT | `play` | `Jalankan Semua — Hitung Phase 1 (Fotometri), Phase 2 (Morfometri), dan Phase 3 (Geometri) berurutan.` | `F5` / `Ctrl+Return` | Primary CTA | PASS |
| Toggle Right Panel | *(Baru)* | A. ICON ONLY | `panel-right` | `Tampilkan/Sembunyikan Panel Analisis — Perluas ruang viewer saat menggambar ROI.` | — | Checkable | PASS |
| Hitung Phase 1/2/3 | `Hitung Phase 1/2/3` | C. TEXT ONLY | — | `Hitung ulang fase aktif tanpa menjalankan ulang fase lain yang tidak perlu.` | — | Secondary CTA | PASS |
| Ekspor Paket Lengkap | `Ekspor Paket Lengkap...` | B. ICON + TEXT | `download` | `Ekspor Paket Lengkap — Simpan seluruh CSV, JSON, Mask PNG, Overlay PNG, dan SVG ke satu folder.` | `Ctrl+S` | Primary Export CTA | PASS |
| Overlay Toggles | 11 checkbox | A/B Compact Icon Toggles | `layers`, `mask`, `contour`, `centerline`, `cross-section`, `circle-fit`, `arc-180`, `sagitta`, `heatmap`, `ellipse`, `tangent` | Tooltip individual per lapisan overlay | — | Checkable | PASS |
