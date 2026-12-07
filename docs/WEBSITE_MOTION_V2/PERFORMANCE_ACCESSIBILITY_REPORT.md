# Performance, Accessibility & Responsive Verification Report (Motion V2)

## 1. Build & Bundle Metrics (Terverifikasi via `npm run build`)
- `tsc --noEmit`: Lulus tanpa error.
- `vite build`: Selesai `2.30s` (exit code `0`).
- **Bundle Size**:
  - `dist/index.html`: `2.74 kB` (`1.03 kB` gzip)
  - `dist/assets/index-*.css`: `71.88 kB` (`11.95 kB` gzip)
  - `dist/assets/index-*.js`: `335.02 kB` (`102.08 kB` gzip)
- **Dependency baru**: `0` (tetap `react`, `react-dom`, `lucide-react`).

## 2. Performa Motion
- Properti animasi utama dibatasi ke `transform`, `opacity`, dan `stroke-dashoffset` (GPU composited).
- Semua event listener (`scroll`, `pointermove`, `visibilitychange`, `IntersectionObserver`) memiliki cleanup lengkap di `useEffect`.
- Pointer parallax memakai `requestAnimationFrame` throttle + passive listener dan nonaktif otomatis pada perangkat sentuh (`pointer: coarse`) & `prefers-reduced-motion`.
- Carousel hanya memuat `eager` untuk slide aktif + tetangga (`prev`/`next`), dan berhenti otomatis saat di luar viewport atau tab browser tersembunyi.

## 3. Aksesibilitas & Reduced Motion
- Hook reaktif `useReducedMotion()` menonaktifkan autoplay carousel & parallax.
- `@media (prefers-reduced-motion: reduce)` menonaktifkan seluruh keyframe & transisi transformasi besar sambil menjaga semua konten tetap terlihat (`opacity: 1`).
- Seluruh kontrol interaktif memiliki `:focus-visible` ring kontras tinggi dan label ARIA Bahasa Indonesia.

## 4. Responsivitas
- Breakpoint terkendali untuk desktop (`1920/1440/1366/1024 px`), tablet (`900/768 px`), dan mobile (`390/360 px`):
  - `.explore-carousel__frame-btn` terkunci `aspect-ratio: 1024 / 575` (zero CLS, zero overflow).
  - `.explore-carousel__footer` dan `.sci-viz__dual` beralih rapi ke 1 kolom pada `<= 768 px`.
  - `.hero-visual__topbar` menggunakan grid 2 kolom desktop & 1 kolom mobile agar posisi tombol tidak pernah bergeser.

## 5. Catatan Jujur Verifikasi Visual Live Browser
Chrome DevTools remote debugging lokal tidak aktif pada lingkungan eksekusi ini, sehingga verifikasi produksi dilakukan melalui TypeScript strict check, Vite production build, dan inspeksi kode CSS/TSX. Verifikasi tampilan langsung dapat diperiksa langsung pada deployment Vercel `https://hilalone-website.vercel.app/#beranda` setelah push ke `main`.
