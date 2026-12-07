# SKILLS_USED — Catatan Penggunaan UI/UX Skills

Dokumen ini mencatat secara jujur seluruh repositori skill, berkas referensi yang dibaca, query pencarian yang dijalankan, serta rekomendasi yang diterapkan maupun ditolak pada audit UI/UX **HILALONE Quantitative Hilal Analysis (Phase 1–3)**.

---

## 1. UI/UX Pro Max

- **Repository**: `https://github.com/nextlevelbuilder/ui-ux-pro-max-skill`
- **Branch**: `main`
- **Skill**: `.claude/skills/ui-ux-pro-max/SKILL.md`
- **Berkas referensi yang dibaca**:
  - `.claude/skills/ui-ux-pro-max/SKILL.md`
  - `.claude/skills/ui-ux-pro-max/references/pro-rules.md`
- **Query `scripts/search.py` yang dijalankan**:
  1. `scripts/search.py "scientific desktop application astronomy quantitative image analysis" --design-system --variance 3 --motion 2 --density 8 -p "HILALONE Quantitative Analysis"` → Hasil: Pattern `App Shell`, Style `Minimalism & Swiss Style`, Density `8/10 Dense/Dashboard`, Motion `2/10 Subtle`, checklist *no emojis*, *focus visible*, *contrast >= 4.5:1*.
  2. `scripts/search.py "scientific desktop toolbar icon tooltip accessible" --domain icons` → Hasil: `icon-context-accessibility` (single outline icon family, decorative icon hidden beside text, standalone icon controls wajib memiliki accessible name + state `checked/pressed` + tooltip).
  3. `scripts/search.py "desktop image analysis workflow ROI selection" --domain ux` → Hasil: image optimization & container scaling tanpa overflow.
  4. `scripts/search.py "scientific histogram curvature data visualization" --domain chart` → Hasil: `Line with Confidence Band` (dual encoding solid vs dashed line, jangan warna saja, table fallback + hover readout + reset view).
  5. `scripts/search.py "dark scientific application readable typography" --domain typography` → Hasil: `Modern Dark Cinema (Inter System)` & monospace untuk angka/label teknis.
  6. `scripts/search.py "professional astronomy software color system" --domain color` → Hasil: 3 palet light-mode (`LMS`, `B2B Service`, `Real Estate`).
  7. `scripts/search.py "desktop scientific analysis tools" --domain product` → Hasil: `Calculator & Unit Converter` (Minimalism & Swiss Style, Dark Mode OLED, hirarki tombol jelas).
  8. `scripts/search.py "dark professional scientific software" --domain style` → Hasil: `Adobe Spectrum` (tokenized color, dense legible controls, strong focus states), `Dark Mode (OLED)` (deep navy/midnight blue, low white emission, minimal glow), `Cyberpunk UI`.

### Rekomendasi yang Diterapkan
- **App Shell + Dense Scientific Layout (`variance 3 / density 8 / motion 2`)**: Viewer menjadi pusat kerja, panel kanan dapat diubah ukurannya (`QSplitter`) & di-collapse, zero dekorasi marketing.
- **Single Outline SVG Icon Family (`icon-context-accessibility`)**: Ikon SVG Lucide-style 24×24 (`stroke-width="1.8"`), tanpa emoji, dengan `setAccessibleName`, `setAccessibleDescription`, `setToolTip`, `setStatusTip`, dan state `Normal / Hover / Active / Disabled`.
- **Dual Encoding pada Grafik (`chart` domain)**: Garis solid vs putus-putus, legenda non-overlapping, hover readout koordinat & nilai presisi, serta tabel nilai penuh sebagai fallback aksesibel.
- **Token Warna Semantik (`Adobe Spectrum` + `Dark Mode OLED`)**: Mempertahankan identitas warna *Standard Dark* (deep navy `#0B1220`) dan *Night Vision Red* (`#120608`) HILALONE dengan kontras teks ≥ 4.5:1 dan focus ring yang jelas.

### Rekomendasi yang Ditolak & Alasannya
- **Palet warna hasil `--domain color` (`LMS`, `B2B Service`, `Real Estate` — latar putih `#F8FAFC`)**: Ditolak karena HILALONE adalah aplikasi astronomi malam (*Standard Dark* & *Night Vision Red*); latar terang menyilaukan mata pengamat.
- **Gaya `Cyberpunk UI`, `Word Cloud`, `3D Volumetric`, `Neumorphism`**: Ditolak karena tidak relevan dengan perangkat lunak ilmiah astronomi desktop dan menambah kebisingan visual.
- **Stack Web / GSAP ScrollTrigger / React / Tailwind**: Ditolak karena HILALONE menggunakan **Python 3.10.11 + PySide6 (Qt Widgets)**; seluruh implementasi memakai primitif native Qt (`QToolButton`, `QToolBar`, `QSvgRenderer`, `QSplitter`, `QPainter`).

---

## 2. Design Slop

- **Repository**: `https://github.com/wpgaurav/design-slop`
- **Branch**: `main`
- **Berkas referensi yang dibaca**:
  - `SKILL.md`
  - `references/slop-patterns.md`
  - `references/before-after-examples.md`
  - *(Folder `rules/` tidak tersedia pada struktur branch `main` saat diunduh.)*

### Rekomendasi yang Diterapkan (Prinsip: DELETE → REDUCE → RECONCILE → RESTYLE)
- **Menghapus Card Soup**: Mengganti 4 kotak `QFrame#kpiCard` terpisah pada Phase 1 menjadi strip metrik ilmiah rata dengan pembatas hairline `1px` dan tipografi monospasi untuk angka.
- **Menghilangkan Nested Borders / Container Berlebihan**: Meratakan `QGroupBox` bersarang dengan pembatas tipis `1px` dan spasi yang konsisten (tanpa `border >= 2px` pada kontainer rounded, kecuali *focus ring* / *selected state*).
- **Menghapus Pengulangan & Microcopy Tidak Jelas**: Memperbaiki bug mnemonic Qt `&` (`Geometri _180°` → `Geometri && 180°`), menyederhanakan label panjang menjadi ikon + tooltip terstandar (`NAMA ALAT — Penjelasan singkat. [Shortcut]`).
- **Kejujuran Ilmiah & State Lengkap**: Tidak pernah mengganti `Not Available` dengan `0`, menampilkan status `STALE` saat ROI/source berubah, dan selalu menampilkan dasar kriteria pada status *Fit Quality*.
