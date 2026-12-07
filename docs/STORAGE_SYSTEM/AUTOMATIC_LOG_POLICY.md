# Automatic Log Policy (`AUTOMATIC_LOG_POLICY.md`)

## Lokasi Log Sesi Otomatis

Saat pengguna membuka sumber (mis. `D:\Observasi Hilal\moon.avi`), HILALONE membuat satu file log sesi otomatis di folder sumber tersebut:

```text
D:\Observasi Hilal\moon_HILALONE_Log_20261207_154500.log
```

## Kebijakan Buffer & Append

1. **Sebelum Sumber Dibuka (Startup)**:
   - Seluruh baris log startup dibuffer di memori sementara (`SourceSessionLogManager._startup_buffer`).
   - Aplikasi tidak membuat folder output sembarangan sebelum pengguna membuka berkas.
2. **Saat Sumber Pertama Dibuka**:
   - Buffer startup disalin **tepat satu kali** ke file log sesi di folder sumber (nol duplikasi).
   - Seluruh log berikutnya (pemrosesan, stacking, AHD, kuantitatif, ekspor) ditambahkan (*append*) ke file sesi yang sama.
3. **Thread Safety**:
   - Seluruh operasi tulis dilindungi `threading.RLock` dan langsung di-`flush()`, sehingga beberapa background worker tidak menyebabkan baris terpotong atau berkas korup.
4. **Pergantian Sumber**:
   - Saat pengguna membuka sumber dari folder baru, log sesi lama ditutup dengan aman di folder lama (tidak dipindah secara retroaktif) dan log sesi baru dimulai di folder sumber baru.
5. **Fallback Tutup Tanpa Sumber**:
   - Bila aplikasi ditutup sebelum ada citra/video dibuka, buffer startup disimpan ke `%LOCALAPPDATA%\HILALONE\Logs\diagnostics\`.
