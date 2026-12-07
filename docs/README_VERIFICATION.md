# Checklist Verifikasi README (`README_VERIFICATION.md`)

Verifikasi silang antara `README.md` baru, source code di `src/hilalone/`, dan lingkungan aktual (`.venv`).

| No | Kriteria Verifikasi | Bukti Pemeriksaan | Status |
|---|---|---|---|
| 1 | `BASIC` dijelaskan sebagai workflow pemrosesan utama tanpa profil Medium/High di UI | `main_window.py` (`profile_combo` disembunyikan & dikunci ke `BASIC`) | **VERIFIED** |
| 2 | Tidak ada fitur yang sudah dihapus masih ditulis sebagai aktif | Tidak menyebut pilihan Medium/High, tombol Start Calibration mandiri, atau klaim *"tanpa AI"* | **VERIFIED** |
| 3 | Fitur baru aktif tercantum akurat (AHD ALPHA, Quantitative Phase 1–3, Curves, Source-Based Storage) | Terverifikasi di `src/hilalone/ahd/`, `src/hilalone/quantitative/`, `curves_window.py`, `core/storage/` | **VERIFIED** |
| 4 | Fitur *partial/planned* dipisahkan jelas dari fitur *implemented* | Bagian *Format Input*, *Keterbatasan*, dan *Status Proyek* memisahkan RAW terbatas, AHD ALPHA, dan ekspor Curves/Metadata | **VERIFIED** |
| 5 | Format input sesuai `supported_extensions()` + video/SER | PNG, JPG/JPEG, BMP, TIFF, FITS, RAW (`rawpy`), MP4/MOV/AVI, SER | **VERIFIED** |
| 6 | Versi library & Python sesuai `requirements-runtime.txt` & `pyproject.toml` | Python 3.10.11, PySide6 6.12.0, NumPy 2.2.6, Astropy 6.1.7, SciPy 1.15.3, PyTorch 2.14.1+cpu, Ultralytics 8.4.222, dll. | **VERIFIED** |
| 7 | Perintah instalasi & jalankan aplikasi valid | `requirements-runtime.txt`, `run_hilalone.bat`, `python -m hilalone.main`, `pytest`, `build_windows.bat`, `build_installer.bat` | **VERIFIED** |
| 8 | Seluruh tautan internal di `README.md` valid | `AGENTS.md`, `docs/PRODUCT_AUDIT.md`, `BUILD_README.md` semuanya ada di workspace | **VERIFIED** |
| 9 | Tidak ada perubahan pada source code aplikasi, requirements, atau source website | Hanya membuat/memperbarui `README.md` dan 3 dokumen audit di `docs/` | **VERIFIED** |
