# Output Filename Convention (`OUTPUT_FILENAME_CONVENTION.md`)

## Format Standar

```text
<source_stem>_<output_type>_<YYYYMMDD_HHMMSS>.<ext>
```

## Contoh Nama Berkas

| Fitur | Contoh Nama Berkas |
|---|---|
| Quick Snapshot | `moon_snapshot_20261207_154500.png` |
| Histogram PNG | `moon_histogram_20261207_154500.png` |
| Histogram CSV | `moon_histogram_data_20261207_154500.csv` |
| Image Processing Linear | `moon_processed_linear_medium_20261207_154500.fits` |
| Image Processing TIFF | `moon_processed_linear_medium_20261207_154500.tif` |
| Stacking Result | `moon_stacked_medium_20261207_154500.fits` |
| AHD Detection | `moon_AHD_detection_20261207_154500.png` |
| Quantitative Phase 1 | `moon_phase1_photometry_20261207_154500.csv` |
| Quantitative Phase 2 | `moon_phase2_morphometry_20261207_154500.json` |
| Quantitative Phase 3 | `moon_phase3_geometry_20261207_154500.json` |
| Automatic Session Log | `moon_HILALONE_Log_20261207_154500.log` |

## Sanitasi & Anti-Collision

- Karakter terlarang Windows (`< > : " / \ | ? *`) diganti `_` dan spasi/titik ujung dibersihkan.
- Nama tercadang Windows (`CON`, `PRN`, `AUX`, `NUL`, `COM1..9`, `LPT1..9`) diberi akhiran `_file`.
- Bila berkas dengan nama sama sudah ada, sistem menambahkan `_001`, `_002`, dst. tanpa pernah menimpa berkas lama maupun berkas sumber asli.
