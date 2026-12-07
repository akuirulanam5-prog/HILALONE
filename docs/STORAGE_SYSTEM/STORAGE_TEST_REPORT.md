# Storage System Test Report (`STORAGE_TEST_REPORT.md`)

**Suite Pengujian**: `tests/test_unified_output_directory.py` & `tests/test_automated_hilal_ui_overhaul.py`  
**Hasil**: **14/14 passed (`100%`)**

| Test | Cakupan | Status |
|---|---|---|
| Test A — Single Image | Histogram PNG/CSV, Snapshot, Processed image, & Session Log ke folder citra sumber | PASS |
| Test B — Video | `moon.avi` → Snapshot, Histogram, AHD Detection, Quantitative, & Session Log ke folder video | PASS |
| Test C — Multiple Images | 1 folder sama, 2 subfolder (*common parent*), & lintas drive (`needs_user_directory_choice=True`, tolak `C:\`) | PASS |
| Test D — Change Source | Pindah Folder A → Folder B; worker A tetap simpan ke Folder A; log lama A tetap utuh | PASS |
| Test E — Save Dialogs | Initial directory `MainWindow`, `LogManager`, menu `Open Source Folder`, & seluruh target ekspor | PASS |
| Test F — Collision & Guard | Auto-suffix `_001`/`_002`, penolakan overwrite sumber (`StoragePermissionError`), zero `.tmp`, sanitasi Windows | PASS |
| Test G — Permission | Folder hilang, bukan direktori, simulasi read-only / permission denied tanpa silent fallback | PASS |
| Test H — Autosave Log | Buffer startup disalin 1x (nol duplikasi), 4 worker thread paralel (40 baris utuh), fallback AppData | PASS |
| Test I — Regression | 6/6 tes `test_automated_hilal_ui_overhaul.py` lulus tanpa regresi UI/toolbar bawah | PASS |
