# HILALONE Motion Design System V2

Sumber definisi: `website/src/styles/motion.css`, `website/src/hooks/useReducedMotion.ts`, `website/src/hooks/usePointerParallax.ts`, `website/src/hooks/useScrollReveal.ts`.

## 1. Token Durasi Terpusat
- `--motion-instant: 120ms` — press feedback (`scale(0.96–0.98)`), toggle state.
- `--motion-hover: 180ms` — hover lift, border highlight, warna tombol/ikon.
- `--motion-tab: 220ms` — pergantian tab, sticky navbar scrolled state, chevron rotasi.
- `--motion-content: 320ms` — reveal konten tab, drawer ekspansi (`grid-template-rows`), layered deck depth.
- `--motion-carousel: 620ms` — horizontal slide + depth crossfade pada `EXPLORE HILALONE`.

## 2. Kurva Easing (Tanpa Bounce / Elastic Default)
- `--ease-enter: cubic-bezier(0.16, 1, 0.3, 1)` — entrance decelerating cepat & presisi.
- `--ease-showcase: cubic-bezier(0.22, 1, 0.36, 1)` — transisi showcase & carousel.
- `--ease-surface: cubic-bezier(0.32, 0.72, 0, 1)` — panel, drawer, dan pergerakan layer depth.
- `--ease-reversible: cubic-bezier(0.4, 0, 0.2, 1)` — state bolak-balik (hover, navbar, opacity).

## 3. Peta Penerapan per Section
- **Hero (`HeroSection.tsx`)**: Panggung khusus `THE CRESCENT IN MOTION` (`pathLength=100` full stroke-draw → fill fade-in, 2 orbit berlawanan arah, pointer parallax desktop ≤ `6px`).
- **Explore (`ExploreHilaloneSection.tsx`)**: Automatic Product Screenshot Carousel (`6000ms`, 5 slide aktual v1.2.0).
- **Quantitative (`QuantitativeSection.tsx` + `ScientificVizMini.tsx`)**: Ilustrasi SVG animasi untuk Photometry, Morphometry, dan Geometry/Curvature interaktif (dengan satuan & label contoh sampel eksplisit).
- **Preview Gallery (`PreviewGallerySection.tsx`)**: Layered 2-tier cinematic depth hover pada `.gallery-deck` + `ScreenshotLightbox`.
- **Download (`DownloadSection.tsx`)**: Umpan balik klik unduh instan tanpa fake progress + smooth release notes drawer (`grid-template-rows`).
