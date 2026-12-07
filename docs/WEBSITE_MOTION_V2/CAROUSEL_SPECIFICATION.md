# Automatic Product Screenshot Carousel Specification (`EXPLORE HILALONE`)

Komponen: `website/src/components/ProductScreenshotCarousel.tsx` & `website/src/sections/ExploreHilaloneSection.tsx`.

## 1. Daftar 5 Slide Aktual HILALONE v1.2.0 (`1024×575` WebP)
1. **Main Application** — `real-01-welcome-dark.webp`
2. **Automated Image Processing (Workflow BASIC)** — `real-03-processing-result.webp`
3. **Automatic Hilal Detection (YOLO11n Deep Scan)** — `real-04-ahd-detection.webp`
4. **Quantitative Photometric Analysis (Phase 1)** — `real-quant-phase1-photometry.webp`
5. **Crescent Morphometry & Geometrical Analysis (Phase 2 & 3)** — `real-quant-phase3-geometry.webp`

## 2. Aturan Autoplay & State Machine
- **Interval**: `6000 ms`, dijalankan oleh **satu** `setTimeout` tunggal yang selalu dibersihkan pada cleanup React `useEffect`.
- **Kondisi Aktif (`isPlaying`)**:
  - `inViewport === true` (via `IntersectionObserver`, threshold `0.25`)
  - `!prefersReducedMotion`
  - `!isHovered && !isFocused && !isTabHidden && !isDragging && !isManualPaused && lightboxIdx === null`
- **Reset Manual**: Klik Prev, Next, Dot, ArrowLeft/ArrowRight, atau Swipe langsung mereset `progressCycle` dan memulai ulang interval `6000 ms` penuh tanpa kembali ke slide 0 saat hover berakhir.

## 3. Touch Gesture & Preloading
- `touch-action: pan-y` dengan *directional axis lock* (`|dx| >= |dy|`) agar scroll vertikal halaman tidak terganggu.
- Threshold snap: jarak `>= 52 px` atau kecepatan flick `>= 0.38 px/ms`, interruptible dengan pointer capture.
- Preload cerdas: hanya slide `[prev, active, next]` yang memakai `loading="eager"`; slide lain tetap `loading="lazy"`.

## 4. Aksesibilitas
- `role="region" aria-roledescription="carousel"`, tombol Prev/Next/Pause/Dots berlabel Bahasa Indonesia, dukungan `ArrowLeft`/`ArrowRight`, integrasi `ScreenshotLightbox` dengan `Escape` close.
- Saat `prefers-reduced-motion: reduce`: autoplay otomatis nonaktif, progress bar beralih ke indikator statis, kontrol manual tetap aktif penuh.
