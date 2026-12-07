# HILALONE Startup Audit & Optimization Profile (`STARTUP_PROFILE.md`)

**Versi Aplikasi**: HILALONE v1.1.3  
**Perangkat Pengujian**: Windows 10 x64 (Build 10.0.19045), Python 3.10.11 (`.venv`), PySide6 6.12.0  
**Mode Packaging**: PyInstaller **ONE-DIR** (`exclude_binaries=True` + `COLLECT` di `HILALONE.spec`)

---

## 1. Root Cause Jendela Kecil Berkedip (Detik 00:13 & 00:16 pada Video Pengguna)

Hasil inspeksi frame video dan *event hook* `QWidget.setVisible` selama konstruksi `MainWindow` menemukan **penyebab pasti** munculnya jendela-jendela kecil bertajuk `"HILAL..."` / `"HILALONE"` dengan ikon bulan sabit sebelum jendela utama tampil:

Di dalam `MainWindow._build_processing_card()` (`src/hilalone/gui/main_window.py`), terdapat **4 pemanggilan `.setVisible(True)` pada `QFrame()` yang belum memiliki `parent`** (dipanggil tepat *sebelum* `layout.addWidget(...)`):

1. `self.adv_settings_container.setVisible(True)` (sebelum `acc_nested_adv_settings.content_layout.addWidget(...)`)
2. `self.flat_details_container.setVisible(True)` (sebelum `flat_calib_layout.addWidget(...)`)
3. `self.preview_controls_box.setVisible(True)` (sebelum `acc_nested_preview.content_layout.addWidget(...)`)
4. `self.stacking_result_container.setVisible(True)` (sebelum `acc_nested_results.content_layout.addWidget(...)`)

Di Qt pada Windows, memanggil `.setVisible(True)` pada widget tanpa parent membuat Qt langsung memanggil Win32 `CreateWindowEx` + `ShowWindow` sebagai **top-level window nyata** (mewarisi judul `QApplication.applicationName()` = `"HILALONE"` dan `QApplication.windowIcon()` = ikon HILALONE), lalu beberapa milidetik kemudian menghancurkannya kembali saat `addWidget(...)` melakukan *reparenting*.

**Perbaikan**: Memindahkan seluruh `layout.addWidget(...)` **sebelum** `.setVisible(True)`. Verifikasi dengan hook `QWidget.setVisible` memastikan **`UNPARENTED=0`** (nol jendela hantu).

---

## 2. Pengukuran Startup Sebelum vs Sesudah Optimasi

### A. Import Time (`python -X importtime`)

| Metrik | Sebelum Optimasi | Sesudah Optimasi | Perubahan |
|---|---:|---:|---:|
| Subprocess import wall time | `3.696 s` | `1.854 s` | **-49.8%** |
| `import hilalone.gui.main_window` | `1711.3 ms` | `1009.9 ms` | **-41.0%** |
| `import hilalone.main` | `1641.3 ms` | `541.9 ms` | **-67.0%** |
| `hilalone.gui.resources` (eager `numpy`) | `888.7 ms` | `121.4 ms` | **-86.3%** |
| `hilalone.processing.stacking` + `av` (PyAV) | `560.3 ms` | **`0 ms` (lazy)** | **-100%** |
| `hilalone.updates.github_updater` + `http.client` | `347.3 ms` | **`0 ms` (lazy)** | **-100%** |
| `hilalone.ahd.input_adapter` & `tta_fusion` | `172.8 ms` | **`0 ms` (lazy)** | **-100%** |

### B. 10-Point Startup Timeline (`time.perf_counter()`, Dev `.venv` Warm Start)

| Tahap | Sebelum Optimasi | Sesudah Optimasi (Single Run) |
|---|---:|---:|
| 1. Process start | `0.000 s` | `0.000 s` |
| 2. First Python import | — | `0.867 s` |
| 3. QApplication created | `1.523 s` | `1.081 s` |
| 4. Settings loaded | `1.530 s` | `1.085 s` |
| 5. ThemeManager initialized | `1.573 s` | `1.110 s` |
| 6. MainWindow constructed | `7.816 s` | `4.042 s` |
| 7. First show | — | `4.206 s` |
| 8. First paint completed | `8.030 s` | `4.316 s` |
| 9. Event loop started | `8.011 s` | `4.225 s` |
| 10. Startup ready (post-GUI bg init: `0.085 s`) | `8.012 s` | `4.310 s` |

### C. Pengujian 10x Repeated Warm Start (Dev `.venv`)

- **First Show**: min `3.414 s` | median `4.136 s` | max `12.055 s` (beban CPU latar)
- **First Paint**: min `3.570 s` | median `4.332 s` | max `12.570 s`
- **Exit status**: `10/10` keluar bersih (`exit=0`), nol proses orphan.
- **RAM Startup (RSS)**: **`117.8 MB`**
- **Baseline Cold Start `dist\HILALONE\HILALONE.exe` (build lama sebelum rebuild)**: `16.038 s` (first paint), didominasi I/O disk cold-cache + 4 pembuatan/penghancuran HWND hantu + import eager `av`/PyAV dan `urllib`/`http.client`. *(Build EXE baru belum dijalankan menunggu persetujuan pengguna setelah uji via `run_hilalone.bat`.)*

---

## 3. Audit Lazy Import (Stage B)

Seluruh paket berat berikut telah diverifikasi **TIDAK dimuat (`LEAKED=[]`)** saat `MainWindow` tampil pertama kali:

- `ultralytics`, `torch`, `torchvision` (YOLO AHD hanya dimuat saat AHD dijalankan)
- `cv2`, `astropy`, `photutils`, `scipy`, `skimage`, `matplotlib`, `pandas`
- `av` (PyAV / FFmpeg — sebelumnya bocor lewat `stacking/__init__.py` -> `flat_calibration.py` -> `video_reader.py`)
- `rawpy`, `tifffile`
- `http.client` / `urllib` (sebelumnya bocor lewat `updates/__init__.py` & `update_preferences.py`)
- `hilalone.quantitative` (Phase 1–3 hanya dimuat saat workspace dibuka)
- `hilalone.ahd.detector`, `hilalone.ahd.tta_fusion`, `hilalone.ahd.input_adapter`
- `hilalone.processing.stacking.engine`, `hilalone.processing.stacking.flat_calibration`

Paket yang dimuat saat startup hanya: `PySide6` dan `numpy`.

---

## 4. Audit Packaging PyInstaller & Shortcut (Stage E)

- **Mode Build**: `HILALONE.spec` sudah menggunakan **ONE-DIR** (`exclude_binaries=True` + `COLLECT`), sehingga **tidak ada overhead ekstraksi archive Onefile** ke `%TEMP%`.
- **Console**: `console=False` pada `HILALONE.spec` dan `pythonw.exe` pada `run_hilalone.bat` (tidak memunculkan jendela CMD hitam).
- **Working Directory & Asset**: `get_project_root()` memakai `sys._MEIPASS` (frozen) atau path relatif modul (dev), dan shortcut di `HILALONE.iss` kini menambahkan `WorkingDir: "{app}"` secara eksplisit untuk Start Menu & Desktop.
- **Catatan Bottleneck Sisa**: Pada perangkat uji (laptop Windows 10), waktu ~3.4–4.1 s di `.venv` terdiri dari inisialisasi runtime Python + `PySide6` (`~1.1 s`), `import numpy` + `MainWindow` (`~1.0 s`), serta konstruksi seluruh hirarki widget panel kanan + accordion + ikon (`~1.8 s`). Untuk mencapai `< 2 s` tanpa mengubah desain UI, pemuatan lazy atas sub-card panel kanan yang terlipat dapat dipertimbangkan pada iterasi lanjutan bila diperlukan.

---

## 5. Daftar Berkas yang Diubah

1. `src/hilalone/gui/main_window.py` — Perbaikan 4 `setVisible(True)` sebelum `addWidget(...)`, penghapusan eager import `github_updater`, penundaan `log_application_startup()` ke `run_post_startup_background_init()`.
2. `src/hilalone/main.py` — Instrumentasi 10-titik `time.perf_counter()` dan pemanggilan `run_post_startup_background_init()` pasca-tampilan.
3. `src/hilalone/processing/stacking/__init__.py` — Konversi ke PEP 562 lazy `__getattr__` (menghilangkan `av`/PyAV dari startup).
4. `src/hilalone/updates/__init__.py` & `src/hilalone/updates/update_preferences.py` — Konversi ke lazy import (menghilangkan `http.client`/`urllib` dari startup).
5. `src/hilalone/ahd/__init__.py` — Lazy export `input_adapter` & `tta_fusion`.
6. `src/hilalone/gui/resources.py` — Lazy `import numpy as np` di dalam fungsi trim logo.
7. `HILALONE.iss` — Menambahkan `WorkingDir: "{app}"` pada shortcut Start Menu & Desktop.
