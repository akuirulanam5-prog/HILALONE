# PERFORMANCE_AUDIT — Audit Performa & Sumber Daya Main Application

- Lazy initialization untuk `HistogramWindow`, `CurvesWindow`, `ImageInformationDialog`, `QuantitativeAnalysisWindow`, dan `AhdDetector` (PyTorch/YOLO hanya dimuat saat AHD dinyalakan).
- Seluruh pemrosesan berat (`PipelineWorker`, `StackingWorker`, `AhdWorker`, `QuantitativeAnalysisWorker`) berjalan di `QThread` terpisah.
- Zoom, pan, toggle tema, dan toggle panel kanan tidak menyalin ulang array full-resolution maupun memicu pemrosesan ulang.
