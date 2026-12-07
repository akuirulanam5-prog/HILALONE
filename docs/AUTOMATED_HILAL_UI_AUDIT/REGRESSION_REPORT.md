# REGRESSION_REPORT — HILALONE Automated Hilal Processing UI/UX Overhaul

## Hasil Eksekusi Regresi Penuh (`pytest`)
Seluruh rangkaian uji regresi dijalankan pada virtual environment `.venv` (Python 3.10.11, PySide6 6.12.0):

| Suite Pengujian | Status | Catatan |
|---|---|---|
| `tests/test_automated_hilal_ui_overhaul.py` | **PASS** (5/5) | Compact header, Viewer >= 70%, Preview Layer toolbar, Property Inspector, Non-modal `IMAGE ANALYSIS` dock, Curves Mono/Preset, Night Vision Red 100% zero-cyan. |
| `tests/test_main_ui_audit.py` | **PASS** (7/7) | Ikon SVG, tooltip, aksesibilitas, toggle F8, dan konsistensi Main UI. |
| `tests/test_redesign_ui.py` | **PASS** (23/23) | Kontrak tombol header, preview controls, Histogram/Curves trigger & presets, dan integrasi Image Information. |
| `tests/test_image_viewer_toolbar.py` | **PASS** | Urutan toolbar viewer, zoom, orientasi, negative view, dan theming. |
| `tests/test_gui_smoke.py` | **PASS** (8/8) | Smoke test MainWindow (proporsi right panel diperbarui ke `0.22–0.30` sesuai desain compact workspace). |
| `tests/test_gui_state_management.py` | **PASS** | Transisi state pemrosesan & manajemen panel. |
| `tests/test_console_log_v2.py` | **PASS** | Panel Scientific Processing Log & timeline tracker. |
| `tests/test_quantitative_ui_audit.py` | **PASS** (7/7) | Suite Quantitative Hilal Analysis UI & ikon. |
| `tests/test_quantitative_gui.py` | **PASS** | Integrasi Phase 1, Phase 2, Phase 3 Quantitative GUI. |
| `tests/test_ahd_alpha.py` | **PASS** | Lazy startup AHD, posisi tombol header, dan inferensi CPU YOLO11n. |

**Total Regresi**: **95/95 PASS (0 FAIL)**.

## Catatan Pengujian yang Belum Dilakukan di Lingkungan Ini (`NOT TESTED`)
- Windows Hardware DPI Scaling 125% / 150% pada monitor fisik beresolusi tinggi.
- Instalasi bersih `release\HILALONE_Setup.exe` pada PC Windows eksternal terpisah.
