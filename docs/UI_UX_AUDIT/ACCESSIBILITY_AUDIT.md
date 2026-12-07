# ACCESSIBILITY_AUDIT — Audit Aksesibilitas & Keyboard

| Kriteria | Implementasi pada Quantitative Suite | Status |
|---|---|---:|
| Accessible Name pada seluruh tombol ikon | Setiap `QToolButton` menerima `setAccessibleName()` dan `setAccessibleDescription()` via `apply_tool_button_spec` | **PASS** |
| Tooltip & StatusTip native Qt | Semua 36 spesifikasi ikon memiliki tooltip pola `NAMA — Penjelasan [Shortcut]` dan `statusTip` | **PASS** |
| Indikator Keyboard Focus | `:focus { border: 2px solid #38BDF8; }` (Dark) dan `#FF6B6B` (Night Vision Red) pada `QPushButton` & `QToolButton` | **PASS** |
| Navigasi Keyboard & Shortcut | `F` (Fit), `Ctrl+Z` (Undo), `Ctrl+Y` (Redo), `Ctrl+S` (Export), `Ctrl+Return` (Run All), `Esc` (Batal seleksi/Pan), `Delete` (Hapus ROI fokus) | **PASS** |
| Tidak bergantung pada warna saja | Status fase memakai teks eksplisit (`Belum` / `Selesai` / `Stale`); metrik tidak tersedia memakai teks `Not Available`; grafik memakai garis solid vs putus-putus | **PASS** |
| Kontras Teks (Standard Dark) | `#E2E8F0` di atas `#0B1220` (> 13:1); sekunder `#94A3B8` di atas `#0F192D` (> 6.1:1) | **PASS** |
| Kontras Teks (Night Vision Red) | `#F4CCCC` di atas `#120608` (> 11:1); sekunder `#C99292` di atas `#1A080B` (> 5.4:1) | **PASS** |
| Pengujian screen reader eksternal (NVDA/JAWS) | Properti `QAccessible` aktif secara terprogram; pengujian manual dengan NVDA belum dijalankan di lingkungan otomatis | **NOT TESTED** |
