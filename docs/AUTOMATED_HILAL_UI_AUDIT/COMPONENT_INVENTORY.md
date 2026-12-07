# COMPONENT_INVENTORY & TOOLBAR_AUDIT — HILALONE Main Workspace

## 1. Command Toolbar (Atas — Tinggi ~34 px)
Urutan tombol dipertahankan secara ketat untuk konsistensi navigasi & kompatibilitas kontrak uji:
1. `logo_label` (22×22 px app icon, tooltip versi aplikasi)
2. `btn_quick_night_vision` (`Night Vision` — toggle tema Night Vision Red)
3. `btn_quick_ahd` (`AHD: OFF/ON` — toggle Automatic Hilal Detection)
4. `btn_ahd_conf` (`Conf: ... ▼` — menu mode pemindaian & ambang confidence AHD)
5. `btn_quick_histogram` (icon-only `bar-chart-2`, `[F3]` — buka tab Histogram di `IMAGE ANALYSIS` dock)
6. `btn_quick_curves` (icon-only `trending-up`, `[F4]` — buka tab Kurva di `IMAGE ANALYSIS` dock)
7. `btn_quick_info` (icon-only `info`, `[F2]` — buka Property Inspector Metadata)
8. `btn_quick_console` (icon-only `terminal`, `[F5]` — toggle Console Processing Log)
9. `btn_quick_quantitative` (icon-only `quantitative`, `[F6]` — buka Quantitative Hilal Analysis Suite)

## 2. Viewer Action Toolbar (Bawah Viewer)
- **Grup 1 (Inspeksi & Zoom)**: `magnifier_button`, `zoom_out_button`, `zoom_in_button`, `fit_image_button`, `original_size_button`
- **Grup 2 (Orientasi & Mode)**: `rotate_ccw_button`, `rotate_cw_button`, `flip_horizontal_button`, `flip_vertical_button`, `negative_view_button`
- **Grup 3 (Preview Layer — BARU)**: `preview_layer_button` (`layers` icon + label layer aktif seperti `Final Display ▼`, menu 5 mode layer + `Before / After`)
- **Grup 4 (Ekspor & Layout)**: `save_result_action_button`, `snapshot_button`, `toggle_info_panel_button` (`[F8]`)

## 3. Non-Modal `IMAGE ANALYSIS` Dock (`QDockWidget` Bawah)
- Tab 0: `Histogram` (`HistogramWindow` embedded non-modal)
- Tab 1: `Kurva` (`CurvesWindow` embedded non-modal)
- Dapat di-dock, di-float, atau ditutup tanpa pernah menghalangi interaksi dengan Image Viewer.
