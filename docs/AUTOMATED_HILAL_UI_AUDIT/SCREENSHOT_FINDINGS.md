# SCREENSHOT_FINDINGS — Audit Baseline & Perbandingan Before/After

Bukti visual tersimpan di:
- Baseline (SEBELUM): `docs/AUTOMATED_HILAL_UI_AUDIT/before/` (`01_dark_empty.png` s.d. `10_night_curves.png`)
- Hasil Redesign (SESUDAH): `docs/AUTOMATED_HILAL_UI_AUDIT/after/` (`01_dark_empty.png` s.d. `10_night_curves.png`)

## Temuan Utama & Penyelesaian

| No | Area Audit | Temuan Baseline (Before) | Penyelesaian (After) | Status |
|---|---|---|---|---|
| 1 | Workspace Header | Brand header besar (logo 44px + judul `HILALONE` + subtitle) memakan tinggi layar; tombol teks panjang. | Command Toolbar ringkas (~34px), ikon 22px saja, tombol alat icon-only `32x30` dengan tooltip & shortcut. | PASS |
| 2 | Image Viewer & Right Panel | Viewer ~68%, Right Panel terlalu lebar (~430px) dan penuh dengan accordion `Tampilan Pratinjau`. | Viewer ~74% (`[1000, 340]`), `Preview Layer` (`Final Display ▼`) dipindah ke Viewer Toolbar, accordion pratinjau ganda disembunyikan. | PASS |
| 3 | Image Information & Metadata | Dialog besar `750x520` seperti spreadsheet (nomor baris, grid keras, tombol besar). | Property Inspector `660x440` (`Cari metadata...`, sidebar 5 kategori, daftar borderless tanpa nomor baris, 5 tombol icon-only gelap). | PASS |
| 4 | Histogram & Curves | Jendela popup modal/floating menutupi Image Viewer; Curves punya 4 tombol preset raksasa. | Tertanam non-modal pada `IMAGE ANALYSIS` dock (`QDockWidget` bawah) bertab `Histogram` & `Kurva`; 4 tombol preset diganti 1 dropdown `Preset Kurva ▼`. | PASS |
| 5 | Night Vision Red Parity | Kebocoran warna cyan `#38bdf8` dan biru `#0284c7` pada Histogram canvas, Curves control points, Metadata Inspector, dan splitter putih. | 100% terpusat via `ThemeTokenSet` (`main_processing_tokens.py`); ZERO cyan/blue/green & splitter gelap pada seluruh panel. | PASS |
