# PERFORMANCE_AUDIT — HILALONE Automated Hilal Processing Overhaul

## Ringkasan Efisiensi Sumber Daya
1. **Lazy Initialization Dipertahankan**:
   - `HistogramWindow`, `CurvesWindow`, `ImageInformationDialog`, dan `QuantitativeAnalysisWindow` tetap dibuat secara *lazy* (baru diinstansiasi saat pengguna pertama kali membukanya), sehingga waktu startup `MainWindow` dan konsumsi RAM awal tidak bertambah.
   - Model AHD YOLO11n tidak dimuat saat startup (`AHD: OFF` secara default).
2. **Non-Modal Dock Tanpa Duplikasi Array**:
   - `IMAGE ANALYSIS` dock (`QDockWidget`) menanamkan instance `HistogramWindow` dan `CurvesWindow` tunggal; tidak ada duplikasi buffer citra atau jendela popup baru saat berpindah tab.
3. **Tema Terpusat Ringan**:
   - `ThemeTokenSet` (`dataclass(frozen=True)`) di `main_processing_tokens.py` menggunakan lookup dictionary `O(1)` tanpa pembacaan disk atau parsing ulang berkas eksternal saat toggle Standard Dark ↔ Night Vision Red.
4. **Pemrosesan Berat Tetap di Worker Thread**:
   - Seluruh pipeline stacking, background extraction, enhancement, dan AHD tetap berjalan pada worker thread terpisah; UI tetap responsif.
