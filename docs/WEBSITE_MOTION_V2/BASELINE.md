# HILALONE Website — Motion Experience V2 Baseline Audit

Tanggal Audit: 2026-12-07
Target URL: `https://hilalone-website.vercel.app/#beranda`
Repository: `https://github.com/akuirulanam5-prog/HILALONE`
Commit Baseline: `38435f2` (branch `main`)

## 1. Stack & Konfigurasi Eksisting
- **Framework**: React `19.3.1` + TypeScript `7.0.2`
- **Build Tool**: Vite `8.3.8` (`tsc --noEmit && vite build`)
- **Ikon**: `lucide-react` `1.73.0`
- **Animation Stack**: Pure CSS (`tokens.css`, `global.css`, `motion.css`) + `IntersectionObserver` (`useScrollReveal.ts`) — **tanpa dependency tambahan**.
- **Deployment**: Vercel auto-deploy dari branch `main`.

## 2. Inventaris Section & Status Motion Sebelum V2
| No | Section | Komponen | Status Motion Existing | Gap terhadap V2 |
|---|---|---|---|---|
| 1 | Navbar | `Navbar.tsx` | Sticky header + active link underline | Belum ada transisi halus solid/elevated saat halaman di-scroll |
| 2 | Hero | `HeroSection.tsx` + `HeroVisualShowcase.tsx` | SVG `THE CRESCENT IN MOTION` (stroke-draw + 2 orbit), staggered entrance, mode switcher (`BASIC`/`AHD`/`Night Red`) | Belum ada pointer depth/parallax ringan pada desktop |
| 3 | Explore HILALONE | *(belum ada carousel otomatis)* | `PreviewGallerySection` hanya manual click | **Prioritas #1**: Belum ada Automatic Product Screenshot Carousel (`6000 ms`, viewport-aware, pause on hover/focus/hidden/drag, swipe touch, progress bar, preload tetangga) |
| 4 | Features | `FeaturesSection.tsx` | Hover lift ringan | Perlu konsistensi hover lift + micro-highlight |
| 5 | Quantitative Analysis | `QuantitativeSection.tsx` | Tab switcher + 3 screenshot real Phase 1–3 | Belum ada Animated Scientific Visualization SVG (Photometry, Morphometry, Geometry, Curvature) berbasis data sampel terlabel |
| 6 | Preview Gallery | `PreviewGallerySection.tsx` | Deck 2-layer statis + Lightbox | Belum ada cinematic layered perspective & depth response saat hover |
| 7 | Download & Release | `DownloadSection.tsx` | Copy SHA-256 + tombol download | Belum ada click feedback interaktif & panel ekspansi catatan rilis halus |

## 3. Aset Screenshot Aktual Tersedia (`website/public/images/product/`)
Seluruh aset merupakan tangkapan layar asli HILALONE v1.2.0 (`1024×575` WebP):
1. `real-01-welcome-dark.webp` — Main Application (Standard Dark)
2. `real-03-processing-result.webp` — Automated Image Processing (BASIC, 300 frame `moon.avi`)
3. `real-04-ahd-detection.webp` — Automatic Hilal Detection (AHD ALPHA YOLO11n, `75.5%`)
4. `real-quant-phase1-photometry.webp` — Quantitative Photometric Analysis (Phase 1)
5. `real-quant-phase2-morphometry.webp` — Crescent Morphometry (Phase 2)
6. `real-quant-phase3-geometry.webp` — Geometrical & Curvature Analysis (Phase 3)
7. `real-10-welcome-night.webp` — Night Vision Red Theme

## 4. Catatan Audit Browser
Chrome DevTools remote debugging lokal tidak aktif pada lingkungan eksekusi ini (`DevToolsActivePort` tidak tersedia), sehingga audit visual baseline merujuk pada source code aktual dan tangkapan layar langsung yang diunggah pengguna pada sesi ini.
