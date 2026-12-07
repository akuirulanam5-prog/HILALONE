# Better Web UI Skills & References Applied (Motion V2)

Sumber skill lokal: `C:\Hilalone\.agents\skills\better-web-ui-main\better-web-ui-main\skills\` dan `C:\Hilalone\.agents\skills\design-slop-main\design-slop-main\SKILL.md`.

## 1. Skill Inti yang Dibaca & Diterapkan
1. **`animate` (`skills/animate/SKILL.md` & `reference/README.md`)**:
   - *Motion Operating Model*: Fix structure first → animate only with a job (feedback, orientation, relationship, delight) → bias toward speed → interruptible → reduced-motion up front → prefer CSS/SVG/WAAPI.
   - *Easing*: `cubic-bezier(0.16, 1, 0.3, 1)` (entrance), `cubic-bezier(0.22, 1, 0.36, 1)` (showcase/carousel), `cubic-bezier(0.32, 0.72, 0, 1)` (surface/panel), `ease-in-out` (reversible). Tanpa bounce/elastic default.
   - *Press feedback*: `scale(0.97)`–`scale(0.98)` cepat (`120 ms`).
   - *Gesture (`reference/gesture-interactions.md`)*: Directional locking (horizontal swipe vs vertical scroll), distance + velocity snap, `touch-action: pan-y`, interruptible drag.
   - *Reduced motion*: Nonaktifkan autoplay, orbit kontinu, dan parallax; pertahankan kontrol manual & transisi opacity minimal.
2. **`depth` (`skills/depth/SKILL.md`)**:
   - Layered depth 2-lapis pada Cinematic Product Showcase (`gallery-deck` front/back) dan pointer parallax halus khusus desktop.
   - Two-part shadow logic & restrained hairline borders.
3. **`arrange` (`skills/arrange/SKILL.md`)**:
   - Komposisi berirama tanpa card soup, Hero panggung sabit tidak terhalang, spacing berbasis token.
4. **`polish` (`skills/polish/SKILL.md`)**:
   - Zero layout shift (CLS = 0) pada carousel, showcase, dan tab; rasio gambar terkunci `1024/575`; fokus keyboard jelas (`:focus-visible`).
5. **`design-slop`**:
   - Tidak ada border tebal (`>= 2px`) pada kartu membulat, tidak ada data/klaim palsu, visualisasi ilmiah diberi label eksplisit sebagai contoh profil ilustratif dengan satuan jelas.

## 2. Kendala Performa (Performance Constraints)
- Tanpa menambah dependency runtime baru (tetap `react`, `react-dom`, `lucide-react`).
- Properti animasi dibatasi pada `transform`, `opacity`, dan `stroke-dashoffset`.
- Satu timer tunggal untuk autoplay carousel, berhenti saat tab hidden / keluar viewport / hover / focus / drag.
- Preload hanya slide aktif + tetangga (`prev` dan `next`), bukan seluruh gambar beresolusi tinggi sekaligus.
