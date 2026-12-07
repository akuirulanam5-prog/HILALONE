# MAIN_LAYOUT_AUDIT — Audit Hierarki Layout Utama

- **Struktur**: Menu Bar → Header Brand & Quick Controls → `QSplitter` (Image Viewer 68% + Right Inspector 32%) → Console Panel (hidden by default) → Status Bar.
- **Perbaikan**: Menambahkan `toggle_info_panel()` (`F8` + tombol ikon di toolbar bawah viewer) sehingga pengguna di layar `1280×720` dan `1366×768` dapat memaksimalkan ruang `ImageViewer` secara instan.
