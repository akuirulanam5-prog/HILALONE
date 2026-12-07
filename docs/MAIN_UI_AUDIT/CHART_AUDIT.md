# CHART_AUDIT — Audit Grafik Histogram & Kurva

- `HistogramWindow` (`F3`) dan `CurvesWindow` (`F4`) diinisialisasi secara lazy (tidak membebani startup), mendukung tema Standard Dark & Night Vision Red, dan tidak pernah memodifikasi array ilmiah asli tanpa aksi Apply eksplisit.
- Grafik Quantitative Suite (`PhotometricHistogramChart`, `ThicknessProfileChart`, `CurvatureResidualChart`) diaudit detail pada `docs/UI_UX_AUDIT/CHART_AUDIT.md`.
