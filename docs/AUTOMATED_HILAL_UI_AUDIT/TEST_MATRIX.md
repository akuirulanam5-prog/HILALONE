# TEST_MATRIX — HILALONE Automated Hilal Processing UI/UX Overhaul

| ID | Area Pengujian | Metode | Status |
|---|---|---|---|
| T1 | Compact Command Toolbar (tanpa brand header besar, icon-only + tooltip) | `pytest tests/test_automated_hilal_ui_overhaul.py` | VERIFIED |
| T2 | Proporsi Image Viewer >= 70% pada 1366×768 | `pytest tests/test_automated_hilal_ui_overhaul.py` | VERIFIED |
| T3 | Preview Layer Selector di Viewer Toolbar & hide `acc_nested_preview` | `pytest tests/test_automated_hilal_ui_overhaul.py` | VERIFIED |
| T4 | Property Inspector (search bar, 5 kategori, tanpa nomor baris, dark buttons) | `pytest tests/test_automated_hilal_ui_overhaul.py` + Visual QA | VERIFIED |
| T5 | Non-Modal `IMAGE ANALYSIS` Dock (Histogram & Kurva tidak menutupi viewer) | `pytest tests/test_automated_hilal_ui_overhaul.py` + Visual QA | VERIFIED |
| T6 | Curves Preset dropdown + hide RGB pada citra Mono | `pytest tests/test_automated_hilal_ui_overhaul.py` | VERIFIED |
| T7 | Global Night Vision Red Parity (ZERO cyan/blue pada Histogram, Curves, Info, Dock) | `pytest tests/test_automated_hilal_ui_overhaul.py` + Visual QA | VERIFIED |
| T8 | Regresi Penuh GUI, Viewer Toolbar, AHD, Console Log, Quantitative Suite | `pytest` full regression suite (`95/95` + `13/13` branding) | PASS |
| T9 | Build & Smoke-test `dist\HILALONE\HILALONE.exe` | `build_windows.bat` + launch 5s check (`EXE_RUNNING_AFTER_5S=True`) | PASS |
| T10 | Build Installer `release\HILALONE_Setup.exe` | `build_installer.bat` (Inno Setup 7) | PASS |
| T11 | Windows Hardware DPI Scaling 125% / 150% | Manual di layar fisik Windows | NOT TESTED |
| T12 | Instalasi Bersih pada PC Windows Eksternal | Manual di PC Windows terpisah | NOT TESTED |
