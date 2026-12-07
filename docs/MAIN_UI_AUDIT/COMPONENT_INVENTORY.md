# COMPONENT_INVENTORY — Inventaris Komponen Utama Aplikasi HILALONE

| ID | Component | Location | Function | Signal/Slot | State | Status |
|---|---|---|---|---|---|---|
| M01 | `MainWindow` | `src/hilalone/gui/main_window.py` | Jendela utama desktop HILALONE | Menu, toolbar, worker signals | Active | WORKING |
| M02 | `Menu Bar` (`Open Image`, `Image Processing`, `Tools`, `View`, `Help`) | `main_window.py:_build_menu_bar` | Navigasi fitur utama, pemrosesan, alat, tampilan, bantuan | `QAction.triggered` | Active | WORKING |
| M03 | `Header Brand & Quick Controls` | `main_window.py:_build_header` | Logo, `Night Vision`, `AHD`, `Conf`, `Histogram`, `Kurva`, `Info`, `Console Log`, `Analisis` | `clicked` / `toggled` | Active | PARTIAL *(ikon `Analisis` duplikat dengan `Histogram` & tidak tersinkron Night Vision; belum ada `accessibleName`)* |
| M04 | `ImageViewer` | `src/hilalone/gui/image_viewer.py` | Penampil citra utama, zoom/pan/fit/1:1, loupe, AHD overlay | `zoom_changed`, `pixel_hovered` | Active | WORKING |
| M05 | `Viewer Action Toolbar` (12 `QToolButton`) | `main_window.py:_build_image_action_toolbar` | Loupe, Zoom Out/In, Fit, 1:1, Rot CCW/CW, Flip H/V, Negative, Save, Snapshot | `clicked` / `toggled` / `QMenu` | Enabled saat citra ada | PARTIAL *(tanpa separator pengelompokan, tanpa `accessibleName`/`accessibleDescription`, tooltip tidak seragam)* |
| M06 | `Right Info & Processing Panel` | `main_window.py:_build_info_panel` + `accordion.py` | Input/Sequence, Automated Processing, Advanced Settings, Flat-Field, Preview, Results, Image & Sensor Info | `clicked`, `toggled`, `PipelineWorker` | Expanded/Collapsed accordion | PARTIAL *(label `Pengaturan Lanjutan (Advanced Settings)` terpotong; panel kanan belum dapat di-collapse penuh)* |
| M07 | `Top Panels (Panel A/B/C)` | `src/hilalone/gui/top_panels.py` | Open Image, Frame List, Image Info cepat (hidden by default) | `frame_activated`, `selection_changed` | Toggleable via View menu | WORKING |
| M08 | `Status Bar` | `main_window.py:_setup_status_bar` | Nama file, resolusi, mode, zoom, koordinat piksel | `statusBar().showMessage`, `status_*` | Active | PARTIAL *(separator kosong `| |` di ujung kanan saat tidak hover piksel)* |
| M09 | `ConsoleLogPanel` | `src/hilalone/gui/console_panel.py` | Scientific Processing Log V2 (Normal/Verbose/Debug, filter, search, copy, export) | `LogManager` signals | Hidden by default (`F5`) | WORKING |
| M10 | `HistogramWindow` | `src/hilalone/gui/histogram_window.py` | Analisis histogram & statistik citra non-modal (`F3`) | `set_image_data` | Lazy init | WORKING |
| M11 | `CurvesWindow` | `src/hilalone/gui/curves_window.py` | Transformasi kurva non-modal (`F4`) | `preview_requested`, `apply_requested` | Lazy init | WORKING |
| M12 | `ImageInformationDialog` | `src/hilalone/gui/info_dialog.py` | Metadata & FITS Header Editor (`F2`) | `open_image_information_dialog` | Lazy init | WORKING |
| M13 | `QuantitativeAnalysisWindow` | `src/hilalone/gui/quantitative/quantitative_window.py` | Quantitative Hilal Analysis Suite Phase 1–3 (`F6`) | `open_quantitative_analysis_window` | Lazy init | WORKING |
| M14 | `AboutDialog` & `UpdateDialog` | `about_dialog.py`, `update_dialog.py` | Informasi versi & pembaruan aplikasi | Menu `Help` | Lazy init | WORKING |
