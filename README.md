# HILALONE — Automated Hilal Image Processing

**HILALONE** (`v1.2.0`) adalah perangkat lunak desktop Windows berbasis Python dan PySide6 untuk pembukaan, pengolahan, inspeksi, deteksi kandidat, dan analisis kuantitatif citra pengamatan hilal secara deterministik dengan prinsip *"Enhance the Signal, Never Invent the Signal"*.

---

## Gambaran Umum

HILALONE dirancang untuk pengamat hilal (tim rukyat), peneliti, akademisi astronomi/ilmu falak, dan pegiat astrofotografi yang membutuhkan alur pengolahan citra astronomi yang transparan, konsisten, dan aman terhadap data asli.

Aplikasi ini menyelesaikan masalah umum pengolahan citra sabit tipis—seperti derau latar langit, gradien cahaya senja, serta risiko perubahan data ilmiah oleh penyuntingan visual—dengan menjaga representasi internal **float32 linear**, memisahkan berkas master ilmiah dari tampilan layar, dan mengarahkan seluruh hasil penyimpanan otomatis ke folder sumber tempat citra atau video dibuka.

---

## Fitur Utama

### 1. Image Input & Viewer
- **Pembukaan Berkas Baca-Saja (*Read-Only*)**: Mendukung Single Image, Multiple Images, Folder Sequence, Video (`MP4`, `MOV`, `AVI`), dan video astronomi `SER`.
- **Image Viewer Interaktif**: Zoom (*Fit*, `1:1`, *zoom in/out*), *pan*, rotasi 90° CW/CCW, *flip* horizontal/vertikal, mode **Normal / Negative View**, seleksi ROI manual (*Protected Region*), serta pemilih layer pratinjau (*Final Display*, *Enhanced*, *Background Corrected*, *Background Model*, *Original*).
- **Integritas Kanal & Presisi**: Data diproses dalam `float32` tanpa kuantisasi dini ke 8-bit; citra monokrom tetap monokrom dan citra RGB tetap RGB melalui pemrosesan *luminance-aware*.

### 2. Image Processing
- **Workflow Pemrosesan Utama (`BASIC`)**: Sistem pemrosesan telah disederhanakan untuk menggunakan **satu metode pemrosesan `BASIC` sebagai workflow utama**, tanpa pilihan tingkatan profil pemrosesan (`Medium`/`High`) seperti pada versi sebelumnya.
- **Kalibrasi Flat-Field (Opsional)**: Mendukung pemuatan Master Flat secara universal (single image, multi-gambar, folder, video, atau SER) dan terintegrasi langsung ke tombol **Mulai Proses**.
- **Stacking Tanpa Alignment Geometris**: Menggabungkan frame yang kompatibel menggunakan *mean stacking* tanpa *image registration*, *warping*, KOMBAT, *denoise*, maupun *sharpening* otomatis.
- **Background Extraction, Enhancement & Stretch**:
  - Pemodelan latar langit (Polinomial derajat 1/2, TPS RBF, atau Auto RBF) dengan proteksi struktur sabit dan deteksi *overcorrection*.
  - Peningkatan kontras lokal menggunakan CLAHE terbatas (*luminance-aware*).
  - Transformasi tampilan (*Linear + MTF*, *Asinh + MTF*, *Adaptive Asinh + MTF*, dan *GHS + MTF*) yang terpisah dari data linear ilmiah.

### 3. Automatic Hilal Detection (AHD — ALPHA)
- **Model AI Opsional (*Lazy-Loaded*)**: Menggunakan model `YOLO11n` (`hilal_yolo11n_exp3/best.pt`) yang hanya dimuat saat pengguna mengaktifkan fitur AHD.
- **Mode Pemindaian**: Tersedia **Standard Scan** (1 pass cepat) dan **Deep Scan** (Multi-View TTA lintas orientasi dan skala dengan fusion NMS).
- **Kontrol & Overlay**: Pemilihan *confidence threshold* (`0.15`, `0.20`, `0.294` default, `0.45`) serta *bounding box overlay* langsung pada Image Viewer.
- *Catatan*: Skor *confidence* AHD adalah prediksi model AI, bukan penentu visibilitas hilal secara astronomis; verifikasi manusia tetap diperlukan.

### 4. Image Inspection
- **Histogram**: Jendela terpisah dengan skala Linear/Logarithmic, pengaturan *Bins*, tampilan per kanal RGB + rata-rata atau monokrom, statistik citra, serta ekspor grafik PNG dan tabel CSV.
- **Curves Adjustment**: Editor kurva PCHIP interaktif untuk RGB/Luminance maupun kanal Red, Green, Blue secara terpisah beserta preset bawaan (*Linear*, *S-Curve*, *Shadow Lift*, *Highlight Compress*).
- **Metadata Inspector**: Pemeriksa properti citra 5 kategori (termasuk header FITS, EXIF/RAW, video, dan SER), pencarian real-time, salin ke clipboard, serta penyuntingan catatan/keyword kustom dalam sesi tanpa mengubah berkas sumber.
- **Scientific Processing Log**: Console log terpusat dengan *Session ID* (`SES-...`), *Run ID* (`RUN-...`), tiga tingkat detail (*Normal*, *Verbose*, *Debug*), filter modul, dan ekspor ke `.log`, `.jsonl`, `.txt`, `.csv`, serta `.json`.

### 5. Quantitative Hilal Analysis (Phase 1–3)
Tersedia sebagai workspace analisis terpisah yang menerima layer citra serta ROI/deteksi AHD aktif:
- **Phase 1 — Photometric Analysis**: Pengukuran sinyal bersih, estimasi latar langit, SNR, kontras lokal, dan ekspor hasil (CSV, JSON, ROI, histogram).
- **Phase 2 — Dimensional & Morphological Analysis**: Segmentasi wilayah sabit, ekstraksi *centerline*, pengukuran ketebalan serta panjang busur, dan ekspor mask PNG, centerline, CSV/JSON morfometri, serta profil ketebalan.
- **Phase 3 — Geometrical & Curvature Analysis**: *Circle fitting*, *ellipse fitting*, profil kelengkungan sabit, analisis residual sudut, dan ekspor CSV/JSON, geometri SVG, serta overlay PNG.

---

## Format Input yang Didukung

| Kategori | Format | Status Dukungan |
|---|---|---|
| **Citra Ilmiah** | FITS (`.fit`, `.fits`, `.fts`, termasuk Multi-HDU) | Didukung penuh (`astropy`) |
| **Citra Raster** | TIFF 8/16/32-bit (`.tif`, `.tiff`, termasuk Multi-Page), PNG, JPEG, BMP | Didukung penuh (`tifffile`, Qt) |
| **Video & Sequence** | MP4, MOV, AVI, SER (`.ser`), Folder Sequence, Multiple Images | Didukung penuh (`av`/PyAV, `ser_reader`) |
| **RAW Kamera** | CR2, CR3, NEF, ARW, DNG, ORF, RAF, RW2, PEF, SRW | Didukung terbatas (`rawpy`/LibRaw; teruji sintetis, belum diuji luas dengan berkas kamera lapangan asli) |

---

## Alur Penggunaan

1. **Buka Sumber**: Pilih citra tunggal, kumpulan gambar, folder sequence, video, atau berkas SER melalui menu **Open Image**.
2. **Periksa Data**: Tinjau dimensi, kanal, status kompatibilitas sequence, histogram, atau header metadata melalui panel kanan dan toolbar atas.
3. **Proses Otomatis**: Aktifkan kalibrasi Flat-Field bila diperlukan, lalu klik **Mulai Proses** untuk menjalankan alur **BASIC**.
4. **Tinjau Hasil**: Bandingkan layer (*Final Display*, *Enhanced*, *Background Corrected*, *Background Model*, *Original*), buka **Histogram** atau **Kurva**.
5. **Deteksi AHD (Opsional)**: Aktifkan ikon **AHD** pada toolbar atas untuk memindai kandidat sabit.
6. **Analisis Kuantitatif (Opsional)**: Buka **Quantitative Analysis** untuk menjalankan pengukuran Phase 1–3 pada ROI citra.
7. **Simpan & Ekspor**: Simpan hasil linear, pratinjau visual, snapshot, atau laporan pengukuran langsung ke folder sumber aktif.

---

## Antarmuka & Visualisasi

- **Image Viewer**: Kanvas utama dengan toolbar aksi di bagian bawah dan indikator status koordinat/nilai piksel.
- **Tema Observasi**: Mendukung **Standard Dark** dan **Night Vision Red** yang menyelaraskan seluruh panel, ikon, dialog, hingga title bar Windows.
- **Jendela Analisis Terpisah**: Histogram, Curves Adjustment, Metadata Inspector, Console Log, dan Quantitative Analysis dibuka sebagai jendela/panel mandiri agar ruang pandang citra tetap luas.

---

## Output & Sistem Penyimpanan Berbasis Sumber

HILALONE menerapkan **Source-Based Unified Output Directory System** (`src/hilalone/core/storage/`):
- **Folder Default Otomatis**: Seluruh dialog Save/Export (Snapshot, Hasil Pemrosesan, Histogram, Quantitative Phase 1–3, Console Log) secara default mengarah langsung ke **folder tempat berkas citra atau video sumber dibuka**.
- **Session Log Otomatis**: Log sesi (`<nama_sumber>_HILALONE_Log_<timestamp>.log`) ditulis otomatis secara *append-only* dan *thread-safe* di sebelah berkas sumber aktif.
- **Format Output**:
  - Data ilmiah linear: `FITS` dan `TIFF` (`float32` + riwayat proses header).
  - Tampilan visual & overlay: `PNG` dan `SVG` (geometri Phase 3).
  - Data tabular & laporan: `CSV`, `JSON` (termasuk laporan timeline Schema `v2.0`), `JSONL`, `LOG`, dan `TXT`.
- **Proteksi Data**: Penamaan unik anti-collision (`_001`, `_002`), penulisan atomik, validasi izin tulis direktori, dan larangan menimpa berkas sumber asli.

---

## Technology Stack

- **Bahasa & GUI**: Python `3.10.11` (64-bit), PySide6 `6.12.0`
- **Komputasi & Citra**: NumPy `2.2.6`, SciPy `1.15.3`, scikit-image `0.25.2`, OpenCV (`opencv-python-headless==5.1.0.95`), Pillow `12.3.0`
- **Astronomi & Media**: Astropy `6.1.7`, tifffile `2025.5.10`, rawpy `0.27.1`, PyAV (`av==17.1.0`)
- **AI & Visualisasi**: PyTorch CPU (`2.14.1+cpu`), TorchVision (`0.29.2+cpu`), Ultralytics (`8.4.222`), Matplotlib `3.10.9`, Polars `2.0.0`
- **Utilitas & Packaging**: psutil `7.2.2`, requests `2.34.2`, PyInstaller (mode `ONE-DIR`), Inno Setup 7

---

## Instalasi & Penggunaan

### Menjalankan dari Source Code (Windows 10/11 64-bit)

1. Siapkan virtual environment Python `3.10.11` (64-bit) di `.venv` dan pasang dependensi:
   ```bat
   .venv\Scripts\python.exe -m pip install -r requirements-runtime.txt
   ```
   *(Untuk kebutuhan pengujian, gunakan `requirements.txt` yang menyertakan `pytest`.)*
2. Jalankan aplikasi:
   ```bat
   run_hilalone.bat
   ```
   atau melalui PowerShell:
   ```powershell
   $env:PYTHONPATH="src"
   .venv\Scripts\python.exe -m hilalone.main
   ```

### Menjalankan Pengujian Otomatis

```powershell
$env:QT_QPA_PLATFORM="offscreen"
.venv\Scripts\pytest
```

### Menggunakan Versi Executable & Installer

- Hasil build PyInstaller (`ONE-DIR`) berada di `dist\HILALONE\HILALONE.exe` (dibangun lewat `build_windows.bat`).
- Installer Windows (`release\HILALONE_Setup_v1.2.0.exe`) dibangun lewat `build_installer.bat` menggunakan Inno Setup 7 (`HILALONE.iss`).
- Konfigurasi preferensi dan fallback log diagnostik pengguna disimpan di `%LOCALAPPDATA%\HILALONE\`.

---

## Keterbatasan

- **Ketergantungan Kualitas Citra**: Hasil ekstraksi latar, segmentasi Phase 2, dan *fitting* geometri Phase 3 sangat bergantung pada kondisi kontras langit, eksposur, dan ketajaman data pengamatan.
- **Batasan Deteksi AHD**: Fitur AHD berstatus **ALPHA** dan tidak dapat dijadikan bukti tunggal terlihatnya hilal secara syar'i maupun astronomis.
- **Tanpa Alignment Otomatis**: Stacking tidak melakukan *image registration* atau *warping* geometris; frame yang bergeser besar atau tidak kompatibel harus ditinjau pengguna.
- **Kalibrasi Terbatas**: Hanya mendukung kalibrasi Flat-Field opsional (belum menyertakan dark/bias calibration).
- **Ekspor Sebagian Modul**: Ekspor langsung file kurva dari jendela Curves dan ekspor CSV/JSON langsung dari dialog Metadata Inspector belum tersedia pada antarmuka saat ini.

---

## Status Proyek

| Komponen | Status |
|---|---|
| Input & Sequence Manager, Image Viewer, Theme (Dark & Night Vision Red) | **Implemented** |
| Automated Processing (`BASIC` workflow), Flat Calibration, Mean Stacking, Background & Stretch | **Implemented** |
| Histogram, Curves Adjustment, Metadata Inspector, Scientific Log & Unified Source Storage | **Implemented** |
| Quantitative Hilal Analysis (Phase 1–3) | **Implemented** (terverifikasi uji sintetis; uji lapangan lanjutan berjalan) |
| Automatic Hilal Detection (AHD — YOLO11n Exp 3) | **Under Development (ALPHA)** |
| Ekspor file langsung di Curves & Metadata Inspector, serta kalibrasi Dark/Bias | **Planned** |

---

## Author & Lisensi

- **Pengembang**: HILALONE Project (`Copyright (c) 2026 HILALONE Project`)
- **Repositori Resmi**: https://github.com/akuirulanam5-prog/HILALONE
- **Dokumen Terkait**: [AGENTS.md](AGENTS.md), [docs/PRODUCT_AUDIT.md](docs/PRODUCT_AUDIT.md), [BUILD_README.md](BUILD_README.md)
