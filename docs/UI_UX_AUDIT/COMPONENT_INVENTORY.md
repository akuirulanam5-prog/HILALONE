# COMPONENT_INVENTORY — Inventaris Lengkap UI Quantitative Hilal Analysis (Baseline Phase 0)

Inventaris ini disusun langsung dari pembacaan source code `src/hilalone/gui/quantitative/quantitative_window.py`, `quantitative_canvas.py`, `quantitative_charts.py`, dan `quantitative_worker.py` sebelum refaktor UI/UX.

| ID | Phase | Tool / Feature | UI Component | Function | State | Signal/Slot | Status |
|---|---|---|---|---|---|---|---|
| C01 | Cross | Info File Aktif | `QLabel (lbl_file_info)` | Menampilkan nama file, dimensi, dtype | Read-only | `_activate_snapshot` | WORKING |
| C02 | Cross | Badge Domain & Kelas Data | `QLabel (lbl_domain_badge)` | Menampilkan `SourceDomain` & `DataQualityClass` | Read-only | `_activate_snapshot` | WORKING |
| C03 | Cross | Pemilih Layer Sumber | `QComboBox (cmb_source_layer)` | Memilih Linear/Calibrated/Stacked/Original/Enhanced/Display | Enabled | `currentIndexChanged -> _on_source_layer_changed` | WORKING |
| C04 | Cross | Pemilih Kanal Analisis | `QComboBox (cmb_channel)` | Memilih MONO/LUMINANCE/RED/GREEN/BLUE | Enabled | Dibaca di `_build_configs` | PARTIAL *(perubahan kanal tidak menandai hasil lama sebagai STALE)* |
| C05 | Cross | Seed ROI dari AHD | `QPushButton (btn_seed_ahd)` | Mengisi Signal ROI awal dari bbox AHD + sky patches | Enabled bila AHD ada | `clicked -> seed_roi_from_ahd` | WORKING |
| C06 | Cross | Jalankan Semua | `QPushButton (btn_run_all)` | Menjalankan Phase 1 + 2 + 3 berurutan di QThread | Enabled/Disabled saat running | `clicked -> run_analysis("ALL")` | WORKING |
| C07 | Cross | Warning Banner Display Domain | `QFrame (warning_banner)` | Peringatan integritas Class C / Class D | Visible/Hidden | `_activate_snapshot` | WORKING |
| C08 | Cross | Toolbar Gambar ROI & Mask | 9 `QPushButton` teks (`Pan/Inspect`, `Hilal Poly`, `Hilal Rect`, `+ Sky Rect`, `+ Sky Poly`, `Mask Brush`, `Eraser`, `Ujung A`, `Ujung B`) | Memilih alat interaksi canvas | Checkable | `clicked -> _select_tool` | PARTIAL *(teks panjang penuh 1 baris, bukan ikon vektor, tanpa tooltip & accessible name, tidak context-aware)* |
| C09 | Cross | Ukuran Kuas | `QSpinBox (spn_brush)` | Mengatur radius kuas/eraser (1–60 px) | Enabled | `valueChanged -> canvas.set_brush_radius` | WORKING |
| C10 | Cross | Toolbar Navigasi Viewer & ROI | 11 `QPushButton` teks (`Zoom +`, `Zoom -`, `Fit`, `1:1`, `Rot CW`, `Rot CCW`, `Flip H`, `Flip V`, `Undo ROI`, `Redo ROI`, `Reset ROI`) | Transformasi tampilan non-destruktif & riwayat ROI | Clickable | `clicked -> canvas.* / _undo_roi / _redo_roi / _reset_all_roi` | PARTIAL *(teks panjang, tanpa ikon/tooltip/shortcut, Reset ROI tanpa konfirmasi, Undo tidak mencakup Mask Brush)* |
| C11 | Cross | Canvas Interaktif | `QuantitativeCanvas` | Menampilkan citra, ROI, mask, centerline, irisan, lingkaran, 180° ref | Interaktif | `roi_created`, `mask_stroke`, `endpoint_picked`, `cursor_moved` | PARTIAL *(belum ada Escape untuk batal poligon, belum ada legenda ROI, belum ada Undo mask)* |
| C12 | Cross | Baris Overlay Toggles | 11 `QCheckBox` (`ROI` s.d. `Tangen`) | Menyalakan/mematikan tiap layer overlay | Checkable | `toggled -> canvas.set_overlay_flag` | PARTIAL *(11 checkbox sejajar padat & rawan terpotong di 1366×768)* |
| C13 | Cross | Navigasi Phase | `QTabWidget (tabs)` | Berpindah tab Phase 1 / 2 / 3 / Audit & Ekspor | Tab aktif | `currentChanged` | PARTIAL *(bug `&` menjadi garis bawah `_`, belum ada indikator status Selesai/Stale, belum menyinkronkan toolbar konteks)* |
| C14 | P1 | Daftar ROI & Hapus/Auto Sky | `QListWidget (list_rois)`, `btn_rm`, `btn_auto_bg` | Mengelola daftar Signal & Background ROI | Interaktif | `clicked -> _remove_selected_roi / _auto_add_sky_patches` | WORKING |
| C15 | P1 | Pengaturan Fotometri | `cmb_bg_est`, `cmb_noise_est`, `cmb_mbg_mode`, `chk_sigma_clip`, `spn_clip_sigma` | Konfigurasi estimator & sigma clipping | Enabled | Dibaca di `_build_configs` | WORKING |
| C16 | P1 | Hitung Phase 1 | `QPushButton` | Menjalankan Phase 1 saja | Clickable | `clicked -> run_analysis("PHASE1")` | WORKING |
| C17 | P1 | Hasil Fotometri KPI | 4 `QFrame#kpiCard` (Local SNR, Integrated SNR, CNR, Contrast) | Menampilkan 4 metrik ringkasan | Read-only | `_render_phase1` | PARTIAL *(card soup, belum ada status teks terpisah selain warna)* |
| C18 | P1 | Tabel Statistik Region | `QTableWidget (tbl_p1)` | Statistik S1, B1..Bn, Combined | Read-only | `_render_phase1` | WORKING |
| C19 | P1 | Histogram Signal vs BG | `PhotometricHistogramChart` | Distribusi intensitas Signal vs Background | Paint-only | `set_data` | PARTIAL *(belum ada label sumbu X/Y eksplisit, belum ada hover tooltip nilai)* |
| C20 | P2 | Pengaturan Segmentasi & Kalibrasi | `cmb_seg_method`, `cmb_polarity`, `spn_k_sigma`, `spn_cs_step`, `spn_guard_pct`, `chk_cal_enable`, `cmb_cal_unit`, `spn_cal_x/y` | Konfigurasi segmentasi, irisan, endpoint guard, skala | Enabled | Dibaca di `_build_configs` | WORKING |
| C21 | P2 | Aksi Phase 2 | `Hitung Phase 2`, `Reset Ujung Manual`, `Hapus Mask Manual` | Eksekusi & reset khusus Phase 2 | Clickable | `clicked -> run_analysis("PHASE2") / _clear_*` | WORKING |
| C22 | P2 | Tabel Morfometri | `QTableWidget (tbl_p2)` | Menampilkan Area, BBox, Feret, Centerline, Thickness, Sensitivitas | Read-only | `_render_phase2` | WORKING |
| C23 | P2 | Grafik Profil Ketebalan | `ThicknessProfileChart` | Kurva Cross-Section & EDT, klik untuk sorot irisan | Klik aktif | `sample_clicked -> canvas.set_selected_cross_section` | PARTIAL *(belum ada hover tooltip nilai & label sumbu eksplisit)* |
| C24 | P3 | Kartu Klasifikasi 180° | `QFrame (hc_card)` | Menampilkan klasifikasi `<180° / ≈180° / >180° / INDETERMINATE` & disclaimer | Read-only | `_render_phase3` | WORKING *(butuh perapian border/hirarki non-slop)* |
| C25 | P3 | Pengaturan Circle/Ellipse | `cmb_smoothing`, `cmb_loss`, `spn_180_tol`, `Hitung Phase 3` | Konfigurasi smoothing, loss robust, toleransi 180° | Enabled | `clicked -> run_analysis("PHASE3")` | WORKING |
| C26 | P3 | Tabel Geometri & Model | `QTableWidget (tbl_p3)` | Sudut, R, RMSE, Q, S, κ, Tangen, Circle vs Ellipse, Sensitivitas | Read-only | `_render_phase3` | WORKING |
| C27 | P3 | Grafik Kelengkungan & Residual | `CurvatureResidualChart` | Plot `|κ(s)|` vs `1/R` dan residual radial | Paint-only | `set_result` | PARTIAL *(belum ada hover tooltip nilai, belum ada label sumbu & skala Y)* |
| C28 | Audit | Ekspor Paket & Satuan | `Ekspor Paket Lengkap` + 6 tombol ekspor satuan | Ekspor CSV/JSON/PNG/SVG | Clickable | `export_full_bundle_dialog / _export_single` | WORKING |
| C29 | Audit | Teks Audit & Rumus | `QTextEdit (txt_audit)` | Daftar peringatan & dokumentasi rumus | Read-only | `_render_audit_text` | WORKING |
| C30 | Cross | Status Bar | `lbl_cursor_status`, `lbl_run_status` | Koordinat piksel + nilai + status proses | Read-only | `cursor_moved`, `_on_worker_finished` | WORKING |
