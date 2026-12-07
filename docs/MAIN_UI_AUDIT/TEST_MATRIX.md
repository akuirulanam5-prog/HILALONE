# TEST_MATRIX — Matriks Uji Main Application HILALONE

| Area | Cakupan | Bukti Uji | Status |
|---|---|---|---|
| Main Window, Menu, Header, Viewer Toolbar | Seluruh tombol, ikon, tooltip, accessibleName, F8 collapse panel | `tests/test_main_ui_audit.py`, `tests/test_redesign_ui.py` | **PASS** |
| Viewer & Format Multi-Image | PNG, JPEG, BMP, FITS, TIFF, RAW/Bayer, SER, AVI | `tests/test_ahd_alpha.py`, `tests/test_image_viewer_toolbar.py` | **PASS** |
| Processing & State Management | Single/Multi-frame, Progress, Cancel, Linear vs Visual | `tests/test_gui_smoke.py`, `tests/test_gui_state_management.py` | **PASS** |
| Console Log V2 | Normal/Verbose/Debug, Filter, Export | `tests/test_console_log_v2.py`, `tests/test_scientific_logging.py` | **PASS** |
| Quantitative Suite (Phase 1–3) | Fotometri, Morfometri, Geometri 180°, UI Audit | `tests/test_quantitative_*.py` | **PASS** |
| Theme Parity & Visual QA | Standard Dark & Night Vision Red (`before/` vs `after/`) | `docs/MAIN_UI_AUDIT/after/*.png` | **PASS** |
| Hardware Display Scaling 125%/150% & NVDA | Uji manual pada monitor DPI eksternal / NVDA | — | **NOT TESTED** |
