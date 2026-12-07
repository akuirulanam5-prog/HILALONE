# CHART_AUDIT — Audit Visualisasi & Grafik Ilmiah (Phase 1–3)

Seluruh grafik diimplementasikan secara ringan memakai `QPainter` native (`src/hilalone/gui/quantitative/quantitative_charts.py`) tanpa membebani RAM dengan backend Matplotlib interaktif.

| Grafik | Judul & Satuan Sumbu | Legenda & Dual Encoding | Hover Readout | Interaksi | Empty State | Status |
|---|---|---|---|---|---|---:|
| `PhotometricHistogramChart` (Phase 1) | `Intensitas (unit sumber)` & skala densitas | Signal (hijau/solid marker) vs Sky BG (biru/dashed marker) di header luar kurva | Crosshair vertikal + kotak nilai `Bin`, `Signal px`, `Sky BG px` | Hover inspeksi | Pesan langkah berikutnya | **PASS** |
| `ThicknessProfileChart` (Phase 2) | `Posisi Sepanjang Centerline (px)` & `Ketebalan (px)` | Solid (`Cross-Sec`) vs Dashed (`EDT`) + zona *endpoint guard* 5% | Crosshair + kotak `Busur (px, %)`, `Cross-Sec`, `EDT Width` | Klik sorot irisan di canvas; klik ganda reset sorotan | Pesan langkah berikutnya | **PASS** |
| `CurvatureResidualChart` (Phase 3) | Panel atas `|κ(s)| (1/unit)` vs `1/R (--)`; Panel bawah `Residual Radial (unit)` | Garis oranye vs biru putus-putus (`1/R`) & hijau residual terhadap garis nol | Crosshair + kotak `s`, `|κ|`, `R_loc` (atau `Hampir lurus`), `Residual` | Hover inspeksi | Pesan langkah berikutnya | **PASS** |
