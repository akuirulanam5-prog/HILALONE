# ACCESSIBILITY_AUDIT — Audit Aksesibilitas Main Application

| Kriteria | Implementasi | Status |
|---|---|---:|
| `accessibleName` & `accessibleDescription` pada seluruh tombol Header & Viewer Toolbar | Diterapkan pada 20 tombol kontrol utama | **PASS** |
| Tooltip standar & `statusTip` | Diterapkan pada 20 tombol kontrol utama | **PASS** |
| Focus ring keyboard (`:focus`) | `2px` kontras tinggi di `styles.py` untuk Standard Dark & Night Vision Red | **PASS** |
| Shortcut utama | `Ctrl+O`, `Ctrl++/-`, `F2`, `F3`, `F4`, `F5`, `F6`, `F8` | **PASS** |
| Uji screen reader NVDA/JAWS eksternal | Belum diuji pada screen reader pihak ketiga | **NOT TESTED** |
