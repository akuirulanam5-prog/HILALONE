# Source Directory Rules (`SOURCE_DIRECTORY_RULES.md`)

1. **Resolusi Path Sumber**:
   - Single Image, Video (`.avi`, `.mp4`, `.mov`), dan SER: `output_directory = parent_directory(active_source_path)`.
   - Video tidak pernah menggunakan direktori sementara hasil decoding frame.
2. **Perpindahan Sumber Aktif (`switch_active_source`)**:
   - Mengganti gambar/video dari folder lain otomatis memperbarui direktori output default ke folder baru.
   - *Background worker* membawa snapshot `SourceContext` masing-masing sehingga tetap menyimpan hasil ke folder sumber saat pekerjaan dimulai.
3. **Preferensi Default**:
   - `Save outputs beside active source: ON` (aktif secara default).
   - Pengguna tetap bebas mengubah folder tujuan secara manual di dalam dialog Save/Export; pilihan manual tidak mengalahkan folder sumber saat membuka sumber baru.
4. **Penanganan Izin & Error**:
   - Sebelum menulis, `validate_output_directory()` memverifikasi keberadaan folder dan izin tulis.
   - Bila folder read-only, drive eksternal terputus, atau disk penuh, HILALONE menampilkan pesan galat spesifik dalam Bahasa Indonesia dan menawarkan pemilihan folder alternatif — **tidak pernah diam-diam memindahkan hasil ke Documents/Downloads/AppData**.
5. **Akses Cepat**:
   - Menu **Open Image → Buka Folder Sumber & Hasil** (ikon `folder-open`, tooltip *"Buka folder sumber dan hasil penyimpanan."*) membuka folder sumber aktif langsung di Windows Explorer.
