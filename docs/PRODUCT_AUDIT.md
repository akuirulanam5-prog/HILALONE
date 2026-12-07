# Audit Produk & Implementasi Aktual HILALONE (`PRODUCT_AUDIT.md`)

Dokumen ini mencatat hasil audit menyeluruh terhadap source code Python, antarmuka PySide6, konfigurasi build, dependensi, dan dokumentasi lama HILALONE (`v1.1.3`) sebagai dasar penulisan ulang `README.md` dan penyelarasan website.

---

## 1. Ringkasan Inventaris Fitur

### A. ACTIVE FEATURES (Terverifikasi Berfungsi di Source Code & GUI)

1. **Multi-Format Input & Sequence Manager** (`src/hilalone/input_manager/`)
   - Single image, Multiple images, Folder sequence, Video (`MP4`, `MOV`, `AVI` via `av`/PyAV), dan astronomi `SER` (`ser_reader.py`).
   - Format citra: `PNG`, `JPG/JPEG`, `BMP`, `TIFF` (`tifffile`, termasuk pemilihan Multi-Page TIFF), `FITS` (`astropy`, termasuk pemilihan Multi-HDU), dan `RAW` kamera (`CR2`, `CR3`, `NEF`, `ARW`, `DNG`, `ORF`, `RAF`, `RW2`, `PEF`, `SRW` via `rawpy`/LibRaw; teruji dengan file uji sintetis/mock di `tests/test_raw_reader.py`).
   - Sumber selalu dibuka dalam mode baca-saja (*read-only*), konversi internal `float32`, menjaga kanal mono vs RGB.
2. **Interactive Image Viewer & Toolbar Bawah** (`src/hilalone/gui/image_viewer.py`, `main_window.py`)
   - Zoom (`Fit`, `1:1`, zoom in/out), Pan, Rotasi CW/CCW 90°, Flip Horizontal/Vertical, Normal/Negative View, Seleksi ROI manual (Protected Region), serta selector layer pratinjau (**Final Display**, **Enhanced**, **Background Corrected**, **Background Model**, **Original**).
3. **Automated Image Processing — Workflow BASIC** (`src/hilalone/processing/`, `main_window.py`)
   - Satu tombol **Mulai Proses** di worker thread (`PipelineWorker`) dengan profil **BASIC** sebagai workflow utama.
   - Tahapan: Validasi sequence (`SequenceManager`), kalibrasi **Flat-Field opsional** (`flat_calibration.py`, input universal Single/Multi/Folder/Video/SER), **Mean Stacking** tanpa alignment/warping geometris (`stacking/engine.py`), **Background Extraction** (Polinomial derajat 1/2, TPS RBF, atau Auto RBF + safeguard anti-overcorrection), **CLAHE** *luminance-aware* (`enhancement_engine.py`), dan **Histogram Transformation** (Linear + MTF, Asinh + MTF, Adaptive Asinh + MTF, GHS + MTF).
4. **Automatic Hilal Detection — AHD (ALPHA)** (`src/hilalone/ahd/`, `gui/ahd_worker.py`)
   - Model `YOLO11n` (`04_RESULTS/hilal_yolo11n_exp3/weights/best.pt`, fallback `exp2`/`exp1`) dimuat *lazy* saat AHD diaktifkan.
   - Mode scan: **Standard Scan** (1 pass) dan **Deep Scan** (Multi-View TTA 4 orientasi × multi-skala dengan fusion NMS).
   - Confidence threshold preset (`0.15`, `0.20`, `0.294` default, `0.45`), *overlay bounding box* di Image Viewer, cache LRU persisten, dan disclaimer ilmiah bahwa confidence adalah skor model bukan penentu visibilitas astronomis.
5. **Image Inspection Tools** (`gui/histogram_window.py`, `gui/curves_window.py`, `gui/info_dialog.py`)
   - **Histogram Window**: skala Linear/Logarithmic, pengaturan Bins, kanal RGB + Rata-rata atau Mono, gaya garis/batang, crosshair statistik, serta ekspor grafik PNG dan data tabel CSV.
   - **Curves Adjustment**: editor kurva PCHIP interaktif (RGB/Luminance + kanal Red/Green/Blue terpisah pada citra berwarna; preset Linear, S-Curve, Shadow Lift, Highlight Compress) dengan pratinjau langsung.
   - **Metadata Inspector / Editor**: inspeksi 5 kategori metadata (Struktur Data, Observasi, Instrumen, Kamera RAW/Video/SER, Catatan Pengguna), pencarian real-time, salin baris/semua ke clipboard, serta edit/tambah/hapus keyword metadata kustom di sesi (tanpa mengubah file asli).
6. **Quantitative Hilal Analysis (Phase 1–3)** (`src/hilalone/quantitative/`, `gui/quantitative/`)
   - Workspace terpisah dengan sinkronisasi layer citra & ROI/seed AHD dari `MainWindow`.
   - **Phase 1 — Photometric Analysis**: sinyal bersih, latar langit, SNR, kontras lokal, dan ekspor CSV/JSON/ROI/Histogram.
   - **Phase 2 — Dimensional & Morphological Analysis**: segmentasi wilayah sabit, *centerline*, ketebalan sabit, panjang busur, dan ekspor mask PNG, centerline, morphometry CSV/JSON, thickness profile CSV.
   - **Phase 3 — Geometrical & Curvature Analysis**: *circle fitting*, *ellipse fitting*, profil kelengkungan, analisis residual/sudut, dan ekspor CSV/JSON, geometry SVG, serta overlay PNG.
7. **Scientific Processing Log & Console Panel** (`src/hilalone/core/logging/`, `gui/console_panel.py`)
   - Logging terpusat (`SES-...`, `RUN-...`), mode Detail (**Normal**, **Verbose**, **Debug**), filter modul/level, auto-scroll, word-wrap, salin, dan ekspor `.log`/`.jsonl`/`.txt`/`.csv`/`.json`.
   - Laporan timeline pemrosesan JSON Schema `v2.0` (`*_processing_report.json`).
8. **Unified Source-Based Output Directory System** (`src/hilalone/core/storage/`)
   - Seluruh Save/Export manual (Snapshot, Histogram, Processing, Quantitative, Console Log) dan Session Log otomatis (`<sumber>_HILALONE_Log_<timestamp>.log`) diarahkan ke folder file sumber aktif, dilengkapi validasi izin tulis, sanitasi nama, anti-collision (`_001`), proteksi anti-overwrite sumber, penulisan atomik, dan menu **Buka Folder Sumber & Hasil**.
9. **Theme Manager & Desktop Experience** (`gui/styles.py`, `gui/theme/`, `gui/about_dialog.py`, `updates/`)
   - Tema **Standard Dark** dan **Night Vision Red** tersinkron sampai title bar Windows (DWM), toolbar atas 8 ikon HD, fast startup (*lazy import* library berat + atomic first paint), dan pemeriksaan pembaruan GitHub Releases + verifikasi SHA-256 (`updates/`).

---

### B. MODIFIED FEATURES (Berubah Dibanding Dokumentasi/Versi Lama)

| Fitur | Kondisi Lama (README / Website) | Kondisi Aktual di Source Code | Bukti Implementasi |
|---|---|---|---|
| **Processing Profiles** | 3 pilihan profil aktif di UI (`BASIC`, `MEDIUM`, `HIGH`) | **BASIC** menjadi satu-satunya workflow pemrosesan utama; dropdown profil disembunyikan dan dikunci (`setEnabled(False)`, `setVisible(False)`) | `src/hilalone/gui/main_window.py` (`L3260-L3267`, `L5819`) |
| **Kalibrasi Flat-Field** | Dropdown jenis flat terpisah + tombol *Start Calibration* mandiri | Input universal lewat 1 tombol ikon folder (*Single/Multi/Folder/Video/SER* otomatis); tombol *Start Calibration* mandiri disembunyikan & kalibrasi terintegrasi ke **Mulai Proses** | `src/hilalone/gui/main_window.py` (`L3291-L3345`) |
| **Pengaturan Lanjutan** | Terpisah atau terkunci penuh per profil | Tetap tersedia pada accordion *Pengaturan Lanjutan* (Background: Polinomial 1/2, TPS RBF, Auto RBF; CLAHE ON/OFF; Stretch: Linear/Asinh/Adaptive Asinh/GHS + MTF) | `src/hilalone/gui/main_window.py` (`L3200-L3279`) |
| **Lokasi Penyimpanan & Log** | Folder terakhir (`_last_dir`) & log hanya di `%LOCALAPPDATA%\HILALONE\Logs` | Terpusat ke **folder file sumber aktif** melalui `SourceDirectoryManager` (baik Save/Export dialog maupun session log otomatis) | `src/hilalone/core/storage/`, `core/logging/logger.py` |
| **Startup & Toolbar Atas** | Import eager dan ikon toolbar campuran | Lazy import modul berat + atomic DWM first paint; toolbar atas dikelompokkan 8 ikon HD (Night Vision, AHD, Conf, Histogram, Kurva, Info, Console, Quantitative) | `src/hilalone/main.py`, `src/hilalone/gui/main_window.py` |

---

### C. REMOVED / NO LONGER AVAILABLE IN UI FEATURES

1. **Pemilihan Tingkatan Profil `MEDIUM` dan `HIGH` di Antarmuka Utama**: tidak lagi ditawarkan ke pengguna (`profile_combo` disembunyikan & dikunci ke `BASIC`). Definisi konfigurasi internalnya masih ada di `profile_manager.py` untuk kompatibilitas backward test/API, namun tidak aktif sebagai pilihan workflow pengguna.
2. **Tombol *Start Calibration* Flat Mandiri & Dropdown *Jenis Flat***: disembunyikan dari UI (`setVisible(False)`) karena digantikan pemilih universal dan integrasi langsung di **Mulai Proses**.
3. **Pengukuran Pergeseran Otomatis sebelum Stacking (`precheck` posisi)**: utilitas baca-saja tetap ada di `stacking/validator.py`, tetapi alur UI disederhanakan ke validasi struktural & kanal sebelum stacking.

---

### D. PLANNED / PARTIAL FEATURES (Belum Selesai Penuh)

1. **Ekspor/Preset Khusus pada Curves Window**: `CurvesWindow` mendukung penyesuaian kurva real-time dan preset bawaan, namun fitur *Export Curve Graph* atau *Save Curve Preset* ke berkas belum tersedia di UI `curves_window.py`.
2. **Ekspor Berkas Khusus di Metadata Inspector**: `ImageInformationDialog` mendukung pencarian, penyalinan clipboard (baris terpilih / semua), serta edit metadata dalam sesi, tetapi belum memiliki tombol ekspor langsung ke CSV/JSON dari dalam dialog.
3. **Uji Kamera RAW Asli (Lapangan)**: adapter `rawpy` mendukung 10 ekstensi RAW kamera dan lulus uji unit sintetis, namun belum diverifikasi dengan berkas RAW kamera observasi lapangan nyata di berbagai model kamera.
4. **Validasi Ilmiah Lapangan AHD & Quantitative Phase 1–3**: AHD berstatus **ALPHA** (skor model bukan penentu visibilitas astronomis), dan Quantitative Phase 1–3 berjalan lengkap di workspace dengan uji sintetis `pytest`, belum diklaim tervalidasi lintas dataset observasi hilal lapangan secara luas.

---

## 2. Perbandingan dengan `README.md` Lama

| Topik | `README.md` Lama | Kondisi Aktual Sekarang | Tindakan |
|---|---|---|---|
| **Processing Profiles** | Menyebut 3 profil aktif (`BASIC`, `MEDIUM`, `HIGH`) | `BASIC` sebagai workflow pemrosesan utama tanpa pilihan tingkatan profil | Perbarui & tegaskan |
| **AHD (YOLO11n)** | Menyebut *"tidak menggunakan deteksi AI"* | Tersedia sebagai **AHD ALPHA** (*lazy-loaded*, opsional, dengan disclaimer) | Tambahkan akurat |
| **Quantitative Analysis** | Tidak tercantum sama sekali | **Phase 1–3** aktif di toolbar atas & diuji di `tests/test_quantitative_*.py` | Tambahkan akurat |
| **Curves Adjustment** | Hanya disebut sekilas sebagai "Kurva" | Editor PCHIP per-kanal (RGB/Luminance + R/G/B) aktif | Jelaskan ringkas |
| **Unified Source Storage** | Tidak ada (log hanya AppData) | Semua ekspor & session log diarahkan ke folder sumber aktif | Tambahkan akurat |
| **Release Highlights Panjang** | Terlalu detail internal JSON schema di bagian atas | Dipadatkan agar ringkas, profesional, fokus produk | Sederhanakan |
