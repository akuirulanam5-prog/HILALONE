# Living Observatory Motion Implementation & Audit (`MOTION_IMPLEMENTATION.md`)

**Website**: https://hilalone-website.vercel.app  
**Stack**: React 18 + Vite 8 + TypeScript + Vanilla CSS (`tokens.css`, `global.css`, `motion.css`) — tanpa penambahan library animasi berat eksternal.

## 1. Sistem Motion yang Diimplementasikan
1. **Motion Tokens (`website/src/styles/motion.css`)**: `--duration-press (120ms)`, `--duration-fast (180ms)`, `--duration-normal (280ms)`, `--duration-slow (420ms)`, `--ease-out`, `--ease-in-out`, `--reveal-offset (18px)`, `--hover-lift (-3px)`.
2. **Hero Signature — `THE CRESCENT IN MOTION` (`HeroSection.tsx`)**:
   - SVG vektor sabit dengan *stroke-draw* sekali jalan (`1.25 s`) diikuti *soft fill fade-in*, berhenti rapi setelah intro.
   - Dua lintasan orbit tipis dengan penanda titik bergerak sangat lambat (`36 s` & `54 s`), garis referensi koordinat, dan titik bintang halus.
   - Staggered entrance choreography (`40 ms – 320 ms`) yang tidak memblokir interaksi klik.
3. **Top Scroll Progress Bar (`ScrollProgressBar.tsx`)**: indikator `2.5px` berbasis `transform: scaleX(...)` dengan *throttling* `requestAnimationFrame`.
4. **One-Shot Scroll Reveal (`useScrollReveal.ts`)**: `IntersectionObserver` (`threshold: 0.06`, unobserve setelah tampil) dengan pengaman *safety timer* dan dukungan `visibilitychange` (menghentikan animasi latar saat tab tidak aktif).
5. **Micro-Interactions**:
   - Hero 3-mode interactive preview (`BASIC` · `AHD 75.5%` · `Night Red`) menggunakan tangkapan layar asli HILALONE v1.2.0.
   - Quantitative Phase 1–3 tab crossfade (`tabPanelReveal`) & konektor alur visual `01 PHOTOMETRY → 02 MORPHOMETRY → 03 GEOMETRY`.
   - Button hover/press (`scale(0.98)`), download arrow nudge, gallery card lift + gentle zoom (`1.022x`), dan lightbox fade.
6. **Accessibility & Responsive**:
   - `@media (prefers-reduced-motion: reduce)` menonaktifkan seluruh animasi dekoratif, orbit, dan *scroll reveal* sambil menjaga seluruh konten tetap tampil.
   - Pada mobile (`<= 768px`), rotasi orbit dinonaktifkan dan ukuran SVG dikecilkan agar tetap ringan.
   - `section[id] { scroll-margin-top: calc(var(--nav-height) + 16px); }` mencegah header menutupi judul section.

## 2. Catatan Audit Browser Langsung
Verifikasi *live Chrome DevTools* tidak dijalankan pada mesin lokal karena *remote debugging* Chrome tidak aktif (`DevToolsActivePort` tidak tersedia); seluruh audit dilakukan melalui inspeksi source code, build produksi (`tsc --noEmit && vite build`), dan verifikasi aset WebP aktual (`22 KB – 155 KB`).
