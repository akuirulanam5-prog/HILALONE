# Laporan Rilis Final HILALONE v1.2.0 (`RELEASE_REPORT.md`)

**Tanggal Rilis**: 7 Desember 2026  
**Repository**: https://github.com/akuirulanam5-prog/HILALONE  
**Website Resmi**: https://hilalone-website.vercel.app  
**GitHub Release**: https://github.com/akuirulanam5-prog/HILALONE/releases/tag/v1.2.0

---

## Ringkasan 21 Poin Evaluasi Rilis

| No | Item | Hasil Aktual | Status |
|---|---|---|---|
| 1 | **Previous version** | `1.1.3` (tag `v1.1.3`, commit `96dac42`) | **PASS** |
| 2 | **New version** | `1.2.0` (tersinkron di `src/hilalone/__init__.py`, `pyproject.toml`, `file_version_info.txt`, `HILALONE.iss`, `README.md`, `AboutDialog`, `website/src/data/siteConfig.ts`) | **PASS** |
| 3 | **Feature changes** | Penambahan Quantitative Hilal Analysis Phase 1–3, AHD ALPHA (YOLO11n), Source-Based Unified Output Directory System, Curves Adjustment PCHIP per-kanal, penyederhanaan workflow utama ke `BASIC`, optimasi startup (~2,4 s), dan penyempurnaan About/Check for Updates. | **PASS** |
| 4 | **Product audit** | Terdokumentasi lengkap di `docs/PRODUCT_AUDIT.md` dan `docs/RELEASE_1.2.0/FEATURE_VERIFICATION.md`. | **PASS** |
| 5 | **README update** | `README.md` diperbarui sesuai kondisi aktual v1.2.0 dan diverifikasi di `docs/README_VERIFICATION.md`. | **PASS** |
| 6 | **Application build result** | PyInstaller ONE-DIR (`build_windows.bat`) sukses menghasilkan `dist\HILALONE\HILALONE.exe`; smoke test exit `0`, versi log `1.2.0`, first show `2.214 s`, first paint `2.393 s`. | **PASS** |
| 7 | **Installer build result** | Inno Setup 7 (`build_installer.bat`) sukses menghasilkan `release\HILALONE_Setup_v1.2.0.exe`. | **PASS** |
| 8 | **Installer size** | `261,9 MB` (`274.600.209 byte`) | **PASS** |
| 9 | **SHA-256** | `8a74e8d8157bd7827743caa21cde1b4400df59341d193212b89b79d8bdb9bf07` (tersimpan di `release\SHA256SUMS.txt`, `RELEASE_NOTES.md`, GitHub Release, dan `website/src/data/siteConfig.ts`) | **PASS** |
| 10 | **Update notification test** | `tests/test_auto_update_notification.py` lulus (`6/6 passed` pada v1.2.0 dengan target uji `v1.3.0`/`v1.4.0`). | **PASS** |
| 11 | **Check for Updates test** | `tests/test_updater.py` & `tests/test_help_menu_and_update_gui.py` lulus (`100% passed`), menggunakan layanan tunggal GitHub Releases API + verifikasi SHA-256. | **PASS** |
| 12 | **About HILALONE test** | Menampilkan versi dinamis `1.2.0 · Channel: Stable`, ringkasan pembaruan v1.2.0, tautan resmi, dan tombol **Check for Updates** yang terhubung ke layanan update utama. | **PASS** |
| 13 | **Website redesign summary** | Menerapkan skill `better-web-ui-main`, `design-slop-main`, & `ui-ux-pro-max-skill-main` (`.better-web-ui.md`, `WEB_SKILLS_USED.md`); Hero baru (`See the Crescent. Measure the Evidence.`), seksi **Quantitative Hilal Analysis Phase 1–3** interaktif, animasi *crescent arc* + `prefers-reduced-motion`, `npm run build` lulus (`tsc --noEmit` + Vite `2.65 s`). | **PASS** |
| 14 | **Screenshot manifest** | 9 tangkapan layar WebP aktual dari HILALONE v1.2.0 (data demonstrasi sabit sintetis) di `website/public/images/product/` + `SCREENSHOT_MANIFEST.md`. | **PASS** |
| 15 | **Website deployment URL** | `https://hilalone-website.vercel.app` (terhubung ke branch `main` GitHub) | **PASS** (push ke `main`) |
| 16 | **Git commit hash** | `c6c8aca` (`feat: prepare HILALONE v1.2.0 release and refresh website`) | **PASS** |
| 17 | **Git tag** | `v1.2.0` (annotated tag, di-push ke `origin`) | **PASS** |
| 18 | **GitHub release URL** | `https://github.com/akuirulanam5-prog/HILALONE/releases/tag/v1.2.0` (aset: `HILALONE_Setup_v1.2.0.exe` + `SHA256SUMS.txt`, status `--latest` / Stable) | **PASS** |
| 19 | **Vercel deployment & live browser verification** | Push ke `main` memicu deployment otomatis Vercel; verifikasi interaktif via Chrome DevTools di mesin lokal belum dapat dijalankan karena *remote debugging* Chrome belum aktif (`DevToolsActivePort` tidak ditemukan). | **NOT TESTED** (browser lokal) |
| 20 | **Regression tests** | `test_updater.py`, `test_auto_update_notification.py`, `test_help_menu_and_update_gui.py`, `test_unified_output_directory.py`, `test_quantitative_phase1..3.py`, `test_automated_hilal_ui_overhaul.py`, `test_branding_and_resources.py`, `test_environment.py`, & `test_processing_pipeline.py` seluruhnya lulus. | **PASS** |
| 21 | **Remaining limitations** | (1) Instalasi & uninstall `HILALONE_Setup_v1.2.0.exe` pada VM Windows bersih belum dijalankan otomatis (`NOT TESTED`); (2) Verifikasi live browser pada `https://hilalone-website.vercel.app` memerlukan aktivasi Chrome remote debugging atau pemeriksaan manual pengguna; (3) AHD berstatus ALPHA dan adapter RAW kamera belum diuji luas di lapangan. | **PASS** (tercatat jujur) |
