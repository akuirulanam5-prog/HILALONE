# HILALONE v1.2.0 — Quantitative Hilal Analysis

### Yang Baru
- **Quantitative Hilal Analysis (Phase 1–3)**: Workspace analisis kuantitatif terpisah dengan sinkronisasi layer & ROI dari Image Viewer — meliputi **Phase 1 Photometry** (SNR, CNR, kontras lokal, ekspor CSV/JSON), **Phase 2 Morphometry** (segmentasi, *centerline*, ketebalan sabit, ekspor mask PNG/CSV/JSON), dan **Phase 3 Geometry** (*circle/ellipse fitting*, *chord*, *sagitta*, profil kelengkungan, ekspor SVG/overlay PNG/CSV/JSON).
- **Automatic Hilal Detection (AHD — ALPHA)**: Deteksi kandidat hilal opsional berbasis `YOLO11n` (*lazy-loaded*, Standard Scan & Deep Scan TTA, confidence threshold, dan overlay bounding box dengan disclaimer ilmiah).
- **Source-Based Unified Output Directory System**: Seluruh dialog Save/Export (Snapshot, Hasil Pemrosesan, Histogram, Quantitative Phase 1–3, Console Log) serta session log otomatis (`<sumber>_HILALONE_Log_<timestamp>.log`) kini diarahkan langsung ke folder file citra atau video sumber aktif.
- **Penyederhanaan Workflow Utama (`BASIC`)**: Pemrosesan otomatis kini berfokus pada satu workflow utama `BASIC` yang ringkas, disertai pemilih Master Flat universal terpadu dan editor kurva PCHIP per-kanal (`Curves Adjustment`).
- **Penyempurnaan Antarmuka & About HILALONE**: Toolbar atas 8 ikon HD terkelompok, sinkronisasi title bar Windows DWM (*Standard Dark* & *Night Vision Red*), serta tombol **Check for Updates** langsung di dialog **About HILALONE**.

### Perbaikan
- **Startup Jauh Lebih Cepat & Bebas Kedipan**: Perbaikan 4 jendela sementara saat konstruksi UI, *atomic first-paint* via DWM cloak (tanpa layar putih sesaat), dan *lazy import* pustaka berat sehingga waktu *first paint* `HILALONE.exe` turun menjadi `~2,4 detik`.
- **Perbaikan Stabilitas & Keterbacaan**: Pembersihan indikator panah pada tombol *Final Display* dan *Save*, pencegahan overflow teks pada panel kanan, serta pembaruan kompatibilitas pembaruan otomatis GitHub Releases + SHA-256.

### Informasi Unduhan
- **Platform**: Windows 10 / 11 (64-bit, installer per-user)
- **Nama Installer**: `HILALONE_Setup_v1.2.0.exe`
- **Ukuran File**: `261,9 MB` (`274.600.209 byte`)
- **SHA-256**: `8a74e8d8157bd7827743caa21cde1b4400df59341d193212b89b79d8bdb9bf07`
