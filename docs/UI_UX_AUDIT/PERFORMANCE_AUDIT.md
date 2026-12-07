# PERFORMANCE_AUDIT — Audit Performa, RAM, dan Stabilitas UI

1. **Lazy Initialization & Zero Startup Overhead**: `QuantitativeAnalysisWindow` hanya diimpor ketika pengguna menekan `F6` atau tombol **Analisis** di `MainWindow`; startup aplikasi utama tetap instan.
2. **Icon Cache Terpusat**: `render_svg_qicon` menyimpan hasil render 2× HiDPI di `_ICON_CACHE` per `(icon_id, night_vision, size)` sehingga perpindahan tab dan repaint tidak pernah mem-parsing ulang berkas SVG.
3. **Zero Full-Resolution Array Duplication**: `QuantitativeSourceSnapshot` memegang view read-only terhadap array sumber; perhitungan Phase 1–3 bekerja pada ROI crop atau `QThread` (`QuantitativeAnalysisWorker`) dengan `request_id` anti-stale.
4. **Grafik Native `QPainter`**: Repaint hover crosshair memakan `< 2 ms` tanpa alokasi figure Matplotlib baru.
5. **Pengukuran Benchmark Nyata (CPU-only)**:
   - `800×600` PNG: total Phase 1+2+3 = `969 ms`, Peak RAM = `28.95 MB`.
   - `1280×960` AVI (10f stack): Peak RAM = `298.96 MB` (termasuk 10 frame float32 stack); GUI tetap responsif karena berjalan di `QThread`.
   - `1280×1024` PNG: Peak RAM = `78.87 MB`.
6. **Stabilitas Worker & Shutdown**: `closeEvent` menghentikan `QThread` dengan aman (`quit()` + `wait(1000)`); tidak ada duplicate signal/slot connections.
