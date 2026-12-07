# HILALONE Storage Architecture (`STORAGE_ARCHITECTURE.md`)

Sistem penyimpanan terpusat HILALONE (`src/hilalone/core/storage/`) memastikan seluruh fitur manual maupun otomatis menggunakan satu aturan utama:

> **`DEFAULT SAVE DIRECTORY = DIRECTORY OF THE ACTIVE SOURCE IMAGE OR VIDEO`**

## Struktur Modul

| Modul | Tanggung Jawab |
|---|---|
| `source_directory_manager.py` | Layanan singleton terpusat (`SourceDirectoryManager`, `get_source_directory_manager()`) untuk mengelola sumber aktif, folder default, snapshot worker, dan listener perubahan sumber. |
| `output_path_resolver.py` | Resolver `SourceContext` (imutabel) untuk Single Image, Video, SER, Folder Sequence, dan Multiple Images (satu folder vs multi-folder). |
| `filename_generator.py` | Generator nama berkas terstandarisasi `<sumber>_<jenis>_<timestamp>.<ext>` serta sanitasi karakter terlarang Windows. |
| `safe_file_writer.py` | Validasi izin tulis direktori nyata (`mkstemp` probe), anti-collision (`_001`, `_002`), proteksi anti-overwrite file sumber, dan penulisan atomik (`temp` → `fsync` → `os.replace`). |
| `session_log_manager.py` | Penulis log sesi otomatis (`<sumber>_HILALONE_Log_<timestamp>.log`) yang *thread-safe*, mendukung buffer startup, dan fallback AppData bila aplikasi ditutup tanpa sumber. |

## Pemisahan Data Penelitian vs Resource Internal

- **Diarahkan ke Folder Sumber**: Snapshot, Histogram PNG/CSV, Curves export, hasil Image Processing (FITS/TIFF/PNG), AHD export, laporan Quantitative Phase 1–3, Console Log export, dan Session Log otomatis.
- **Tetap di Folder Instalasi / `%LOCALAPPDATA%\HILALONE`**: Bobot model YOLO, lingkungan Python/DLL, preferensi global (`config.ini`), aset ikon, dan cache internal aplikasi.
