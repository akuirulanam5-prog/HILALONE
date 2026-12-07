# TEST_MATRIX — Matriks Verifikasi UI/UX, Fungsi & Regresi

| Kategori | Cakupan Pengujian | Sumber Bukti | Status |
|---|---|---|---|
| A. Icon Registry & SVG | 36 SVG eksis, valid di dev & PyInstaller path, render non-null pada Dark & Night Vision Red | `tests/test_quantitative_ui_audit.py::test_icon_registry_all_36_svgs_exist_and_render_both_themes` | **PASS** |
| B. Tooltip & Accessibility | Seluruh `QToolButton` memiliki ikon, tooltip `NAMA — Penjelasan`, `statusTip`, `accessibleName`, `accessibleDescription` | `tests/test_quantitative_ui_audit.py::test_every_icon_toolbutton_has_tooltip_and_accessibility` | **PASS** |
| C. Phase Navigation & Stale State | `IDLE → VALID → STALE` saat ROI/mask/kanal berubah, Mask Brush Undo/Redo, Escape cancel, Collapse panel kanan | `tests/test_quantitative_ui_audit.py::test_phase_status_stale_tracking_mask_undo_and_escape` | **PASS** |
| D. Desktop Responsiveness | Layout pada `1280×720`, `1366×768`, `1600×900`, `1920×1080`, zero mnemonic `&` bug | `tests/test_quantitative_ui_audit.py::test_desktop_responsiveness_and_no_mnemonic_bug` | **PASS** |
| E. Quantitative Engines (Phase 1–3) | 27 uji sintetis matematis (E17, F16, G21) + 2 uji GUI integrasi & ekspor 12+ berkas | `tests/test_quantitative_phase1..3.py`, `tests/test_quantitative_gui.py` | **PASS** |
| F. Visual QA Before/After | Screenshot rendered `docs/UI_UX_AUDIT/before/` vs `docs/UI_UX_AUDIT/after/` (Dark & Night Vision Red) | `capture_ui_screenshots.py` | **PASS** |
| G. Windows Display Scaling 125%/150% | Ikon dirender 2× HiDPI via `QSvgRenderer` & layout fleksibel `QSplitter`; pengujian fisik pada monitor OS 125%/150% belum dilakukan langsung di hardware eksternal | — | **NOT TESTED** |
| H. Regresi HILALONE Eksisting | AHD Exp 3, Console Log V2, Scientific Logging, Redesign UI, GUI Smoke, State Management, Viewer Toolbar | `pytest` full regression suite | **PASS** |
