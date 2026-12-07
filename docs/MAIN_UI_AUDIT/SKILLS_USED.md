# SKILLS_USED — Catatan Penggunaan UI/UX Skills (Main Application Audit)

## 1. UI/UX Pro Max
- **Repository**: `https://github.com/nextlevelbuilder/ui-ux-pro-max-skill`
- **Branch**: `main` | **Commit SHA**: `d13dcbe`
- **File yang dibaca**: `.claude/skills/ui-ux-pro-max/SKILL.md`, `references/pro-rules.md`.
- **Query `scripts/search.py` yang dijalankan**:
  1. `"professional desktop astronomy image processing software" --design-system --variance 3 --motion 1 --density 7 -p "HILALONE Main Application"` → Pattern `App Shell`, Style `Minimalism & Swiss Style`, Density `7/10`, Motion `1/10 Subtle`.
  2. `"scientific desktop application workflow" --domain product`
  3. `"professional astronomy desktop software" --domain style`
  4. `"desktop toolbar icon accessibility" --domain icons` → `icon-context-accessibility` (single outline family, accessible name + state).
  5. `"desktop image viewer navigation controls" --domain ux`
  6. `"scientific desktop dark interface" --domain color`
  7. `"scientific software typography" --domain typography`
  8. `"astronomy image histogram data visualization" --domain chart`
  9. `"desktop toolbar hover focus feedback" --domain ux` → WCAG 2.2 AAA focus ring (`2px solid`, kontras ≥ 3:1) & hover state jelas.
  10. `"accessible icon button descriptive tooltip" --domain icons`
- **Diterapkan**: App Shell viewer-centric, single outline SVG icon family, `accessibleName`/`accessibleDescription` + tooltip standar, `2px` keyboard focus ring, pengelompokan toolbar dengan separator halus, non-color-only state cues.
- **Tidak diterapkan**: Palet light-mode (`#F8FAFC`) karena HILALONE adalah aplikasi astronomi malam (*Standard Dark* & *Night Vision Red*); gaya `cyberpunk-ui` / `neon glow`; framework web (`React`/`Tailwind`).

## 2. Design Slop
- **Repository**: `https://github.com/wpgaurav/design-slop`
- **Branch**: `main` | **Commit SHA**: `762729e`
- **File yang dibaca**: `SKILL.md`, `references/slop-patterns.md`, `references/before-after-examples.md`.
- **Prinsip diterapkan (`DIAGNOSE → REMOVE → SIMPLIFY → RECONCILE → REFINE`)**:
  - Memperbaiki teks terpotong (`Pengaturan Lanjutan (Advanced Set...`), menghapus separator kosong status bar (`| |`), mengganti ikon duplikat (`Analisis` vs `Histogram`) dengan ikon unik, menambahkan separator grup tipis `1px` pada Viewer Toolbar, dan menambahkan collapse panel kanan agar viewer mendapat ruang maksimal.
