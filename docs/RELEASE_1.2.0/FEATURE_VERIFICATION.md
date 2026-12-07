# Verifikasi Fitur Rilis HILALONE v1.2.0 (`FEATURE_VERIFICATION.md`)

Audit pembekuan fitur (*feature freeze*) sebelum build `HILALONE.exe` dan `HILALONE_Setup_v1.2.0.exe`.

| Kategori | Fitur | Status | Lokasi Implementasi & Uji |
|---|---|---|---|
| **A. Main Application** | Open Single Image, Multiple Images, Folder Sequence | **IMPLEMENTED AND VERIFIED** | `input_manager/`, `tests/test_image_reader.py`, `tests/test_sequence_manager.py` |
| **A. Main Application** | Open Video (`MP4`, `MOV`, `AVI`) & `SER` | **IMPLEMENTED AND VERIFIED** | `adapters/video_reader.py`, `adapters/ser_reader.py`, `tests/test_video_reader.py`, `tests/test_ser_reader.py` |
| **A. Main Application** | Image Viewer (Zoom, Pan, Fit, 1:1, Rotate, Flip, Negative, Preview Layer) | **IMPLEMENTED AND VERIFIED** | `gui/image_viewer.py`, `tests/test_image_viewer_toolbar.py` |
| **A. Main Application** | Save Result & Quick Snapshot | **IMPLEMENTED AND VERIFIED** | `main_window.py`, `output_manager/`, `tests/test_unified_output_directory.py` |
| **B. Image Processing** | Workflow Utama `BASIC` (Mean Stacking tanpa alignment/warping) | **IMPLEMENTED AND VERIFIED** | `processing/processing_pipeline.py`, `processing/stacking/`, `tests/test_processing_pipeline.py` |
| **B. Image Processing** | Flat-Field Calibration (Opsional, pemilih universal) | **IMPLEMENTED AND VERIFIED** | `processing/stacking/flat_calibration.py`, `tests/test_flat_calibration.py` |
| **B. Image Processing** | Background Extraction (Poly 1/2, TPS RBF, Auto RBF), CLAHE, Stretch (MTF/Asinh/GHS) | **IMPLEMENTED AND VERIFIED** | `background_engine.py`, `enhancement_engine.py`, `histogram_engine.py` |
| **B. Image Processing** | Pemisahan Linear (`FITS`/`TIFF` float32) vs Enhanced vs Final Display (`PNG`) | **IMPLEMENTED AND VERIFIED** | `output_manager/pipeline_writer.py`, `tests/test_processing_pipeline.py` |
| **C. AHD** | Model `YOLO11n` (`hilal_yolo11n_exp3/best.pt`, lazy-load, CPU fallback) | **UNDER DEVELOPMENT** (ALPHA) | `ahd/detector.py`, `ahd/models.py`, `tests/test_ahd_alpha.py` |
| **C. AHD** | Standard Scan, Deep Scan TTA, Confidence Threshold, Overlay & Log | **IMPLEMENTED, NOT FULLY TESTED** (lapangan) | `ahd/tta_fusion.py`, `gui/ahd_worker.py` (teruji unit sintetis; skor prediktif perlu verifikasi manusia) |
| **D. Image Inspection** | Histogram (Linear/Log, Bins, RGB+Rata-rata/Mono, Ekspor PNG/CSV) | **IMPLEMENTED AND VERIFIED** | `gui/histogram_window.py`, `tests/test_automated_hilal_ui_overhaul.py` |
| **D. Image Inspection** | Curves Adjustment (PCHIP per-kanal R/G/B/RGB/Luminance) | **IMPLEMENTED AND VERIFIED** | `gui/curves_window.py` |
| **D. Image Inspection** | Metadata Inspector & Editor dalam Sesi | **IMPLEMENTED AND VERIFIED** | `gui/info_dialog.py`, `tests/test_automated_hilal_ui_overhaul.py` |
| **D. Image Inspection** | Scientific Processing Log (Normal/Verbose/Debug, Schema v2.0) | **IMPLEMENTED AND VERIFIED** | `core/logging/`, `tests/test_console_log_v2.py`, `tests/test_processing_report_v2_and_typography.py` |
| **E. Quantitative Analysis** | Phase 1: Photometric Analysis (SNR, CNR, Kontras, CSV/JSON/ROI) | **IMPLEMENTED AND VERIFIED** (uji sintetis) | `quantitative/phase1/`, `tests/test_quantitative_phase1.py` |
| **E. Quantitative Analysis** | Phase 2: Dimensional & Morphological (Mask, Centerline, Ketebalan, Panjang Busur) | **IMPLEMENTED AND VERIFIED** (uji sintetis) | `quantitative/phase2/`, `tests/test_quantitative_phase2.py` |
| **E. Quantitative Analysis** | Phase 3: Geometrical & Curvature (Circle/Ellipse Fit, Chord, Sagitta, SVG/Overlay) | **IMPLEMENTED AND VERIFIED** (uji sintetis) | `quantitative/phase3/`, `tests/test_quantitative_phase3.py`, `tests/test_quantitative_gui.py` |
| **F. Storage** | Source-Based Unified Output Directory & Automatic Session Log | **IMPLEMENTED AND VERIFIED** | `core/storage/`, `tests/test_unified_output_directory.py` |
| **G. Desktop & Updates** | About HILALONE (`v1.2.0`, Channel Stable, Check for Updates) & Auto-Update SHA-256 | **IMPLEMENTED AND VERIFIED** | `gui/about_dialog.py`, `updates/`, `tests/test_help_menu_and_update_gui.py`, `tests/test_updater.py`, `tests/test_auto_update_notification.py` |
| **H. Lainnya** | Adapter Kamera RAW (`rawpy`) | **IMPLEMENTED, NOT FULLY TESTED** | `adapters/raw_reader.py`, `tests/test_raw_reader.py` (belum uji RAW kamera lapangan luas) |
| **H. Lainnya** | Ekspor file langsung di Curves & Metadata Inspector; Dark/Bias Calibration | **NOT IMPLEMENTED** | Direncanakan untuk rilis mendatang |
