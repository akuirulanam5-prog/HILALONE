# UI_UX_FINDINGS — Temuan Audit Main Application HILALONE (Berbasis Bukti)

## CRITICAL
*Tidak ditemukan bug crash, kehilangan data, atau kerusakan pemrosesan ilmiah.*

---

## MAJOR

### [MAJOR] M-01: Seluruh Tombol Ikon Viewer Toolbar & Header Belum Memiliki `accessibleName`, `accessibleDescription`, dan `statusTip`
- **Evidence**: `src/hilalone/gui/main_window.py` (`_build_header` baris 1020–1135, `_build_image_action_toolbar` baris 1178–1351); grep `setAccessibleName` menghasilkan 0 kecocokan di seluruh `main_window.py`.
- **Impact**: Pembaca layar dan navigasi keyboard tidak mendapatkan deskripsi semantik pada 12 tombol icon-only viewer toolbar maupun 8 tombol cepat header.
- **Fix**: Tambahkan `setAccessibleName()`, `setAccessibleDescription()`, `setStatusTip()`, dan tooltip terstandar `Nama Alat — Penjelasan singkat. [Shortcut]` pada seluruh tombol header dan viewer toolbar.
- **Verify**: Jalankan `tests/test_main_ui_audit.py` memastikan 100% tombol ikon memiliki atribut aksesibilitas dan tooltip standar.

### [MAJOR] M-02: Tombol `Analisis` (`btn_quick_quantitative`) Memakai Ikon Duplikat `bar-chart-2` dan Tidak Tersinkron Tema Night Vision Red
- **Evidence**: `main_window.py` baris 1123 (`create_vector_icon("bar-chart-2")`) dan `_apply_theme_to_widgets` baris 2018–2043 (tidak memanggil pembaruan ikon untuk `btn_quick_quantitative`); terlihat jelas di `docs/MAIN_UI_AUDIT/before/night_vision_loaded.png` (ikon `Analisis` tetap biru muda saat tema merah aktif).
- **Impact**: Pengguna sulit membedakan tombol `Histogram` dan `Analisis` secara visual, dan warna ikon merusak konsistensi Night Vision Red.
- **Fix**: Tambahkan ikon vektor SVG khusus `"quantitative"` (busur sabit + sumbu ukur) ke `src/hilalone/gui/icons.py` dan sinkronkan `btn_quick_quantitative` di `_apply_theme_to_widgets()`.
- **Verify**: Bandingkan `before/night_vision_loaded.png` vs `after/night_vision_loaded.png`.

### [MAJOR] M-03: Viewer Action Toolbar Tanpa Pemisah Grup Logis
- **Evidence**: `main_window.py:_build_image_action_toolbar` baris 1299–1308; terlihat di `docs/MAIN_UI_AUDIT/before/dark_loaded.png` (10 tombol ikon berjajar rapat tanpa pemisah antara Navigasi, Orientasi, dan Mode Tampilan).
- **Impact**: Memperlambat pemindaian mata saat mencari kontrol orientasi vs zoom di kondisi observasi gelap.
- **Fix**: Tambahkan pemisah vertikal hairline `1px` antar grup: `Inspeksi & Zoom | Orientasi | Tampilan` dan `Output` di sisi kanan.
- **Verify**: Periksa `after/dark_loaded.png` dan `after/night_vision_loaded.png`.

### [MAJOR] M-04: Panel Kanan (`INFORMASI GAMBAR`) Belum Dapat Di-Collapse untuk Memaksimalkan Ruang Image Viewer
- **Evidence**: `main_window.py` baris 807–827 (`main_splitter.setChildrenCollapsible(False)`, tanpa aksi toggle di menu `View` maupun toolbar).
- **Impact**: Pada layar `1280×720` atau `1366×768`, pengamat tidak bisa menyembunyikan panel kanan sementara untuk melihat citra hilal selebar mungkin.
- **Fix**: Tambahkan `toggle_info_panel()`, aksi menu `View → Panel Informasi & Pemrosesan (F8)`, dan tombol ikon toggle panel kanan di ujung kanan Viewer Toolbar.
- **Verify**: Uji `F8` dan tombol toggle pada `tests/test_main_ui_audit.py`.

---

## MODERATE

### [MODERATE] M-05: Teks Judul `Pengaturan Lanjutan (Advanced Settings)` Terpotong di Panel Kanan
- **Evidence**: `main_window.py` baris 2733; terlihat terpotong menjadi `Pengaturan Lanjutan (Advanced Set` pada `docs/MAIN_UI_AUDIT/before/dark_loaded.png` dan `night_vision_loaded.png`.
- **Impact**: Mengurangi kerapian visual dan keterbacaan panel pemrosesan.
- **Fix**: Ubah judul menjadi `"Pengaturan Lanjutan"` dengan tooltip `"Pengaturan Lanjutan (Advanced Settings) — Konfigurasi background extraction, enhancement, dan profil."`.
- **Verify**: Periksa `after/dark_loaded.png` — judul tampil utuh bersama badge `Poly 1 | CLAHE On`.

### [MODERATE] M-06: Separator Kosong (`| |`) di Ujung Kanan Status Bar & Format Font Non-Tabular
- **Evidence**: `main_window.py:_setup_status_bar` baris 1374–1382 (`status_pixel_info` tetap visible meski teksnya kosong `""`), terlihat pada `docs/MAIN_UI_AUDIT/before/dark_loaded.png`.
- **Impact**: Memunculkan garis vertikal kosong di pojok kanan bawah status bar.
- **Fix**: Sembunyikan `status_pixel_info` saat teks kosong dan tampilkan otomatis saat ada data koordinat piksel; gunakan font monospasi untuk resolusi, zoom, dan piksel.
- **Verify**: Periksa `after/dark_loaded.png` dan uji hover piksel.

---

## MINOR

### [MINOR] M-07: Konsistensi Format Tooltip pada Viewer Toolbar & Header
- **Evidence**: `main_window.py` baris 1192–1346 (campuran format `A / B (...)` dan kalimat panjang).
- **Impact**: Kurang seragam dibanding katalog tooltip Quantitative Suite.
- **Fix**: Standarkan ke format `Nama Alat — Penjelasan singkat. [Shortcut]`.
- **Verify**: Audit di `tests/test_main_ui_audit.py`.
