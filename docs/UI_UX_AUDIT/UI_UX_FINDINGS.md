# UI_UX_FINDINGS — Laporan Audit UI/UX Berbasis Bukti

Klasifikasi keparahan mengikuti standar `design-slop` & spesifikasi proyek: `CRITICAL`, `MAJOR`, `MODERATE`, `MINOR`.

---

## CRITICAL
*Tidak ditemukan bug crash atau kesalahan perhitungan ilmiah pada engine Phase 1–3.*

---

## MAJOR

### [MAJOR] F-01: Toolbar Penuh 20 Tombol Teks Panjang Tanpa Ikon, Pengelompokan Konteks, Tooltip, maupun Accessible Name
- **Evidence**: `src/hilalone/gui/quantitative/quantitative_window.py` (`tool_row1` dan `tool_row2`), terlihat jelas pada `docs/UI_UX_AUDIT/before/dark_phase1_photometry.png`.
- **Impact**: Pada resolusi `1366×768`, 20 tombol teks memakan dua baris penuh di atas canvas, membingungkan pemula (alat Phase 1/2/3 tercampur semua), tidak memiliki tooltip penjelasan maupun `accessibleName` untuk pembaca layar/keyboard.
- **Fix**: Refaktor ke **icon-only `QToolButton`** berbasis SVG Lucide-style terpusat (`icon_registry.py`), kelompokkan berdasarkan fungsi (Navigasi/Transformasi vs Alat Fase Kontekstual), lengkapi setiap tombol dengan tooltip pola `NAMA — Penjelasan [Shortcut]`, `statusTip`, `accessibleName`, dan `accessibleDescription`.
- **Verify**: Buka workspace pada `1280×720` dan `1366×768`; pastikan toolbar rapi 1 baris logis, hover menampilkan tooltip native Qt, dan keyboard Tab + Space mengaktifkan tombol.

### [MAJOR] F-02: Bug Mnemonic Qt (`&` Dirender Sebagai Garis Bawah `_`) pada Tab & GroupBox
- **Evidence**: `quantitative_window.py` (`"Phase 3: Geometri & 180°"`, `"Audit & Ekspor"`, `"Pengaturan Statistik & Sigma Clipping"`, `"Segmentasi Terverifikasi & Pengaturan Morfometri"`), tampak nyata di screenshot baseline (`Geometri _180°`, `Audit _Ekspor`).
- **Impact**: Teks antarmuka terlihat cacat/tidak profesional pada aplikasi desktop Windows.
- **Fix**: Escape seluruh karakter `&` literal menjadi `&&` pada judul tab/groupbox/tombol Qt (atau gunakan pemisah teks yang bersih seperti `Phase 3: Geometri 180°`, `Audit && Ekspor`).
- **Verify**: Periksa screenshot `after/` — tidak ada garis bawah mnemonic liar pada teks mana pun.

### [MAJOR] F-03: Tidak Ada Indikator Status Fase (`Belum dihitung` / `Selesai` / `Stale`) saat Input Berubah
- **Evidence**: `quantitative_window.py` (`_on_roi_created`, `_on_mask_stroke`, `_on_source_layer_changed`, `cmb_channel`).
- **Impact**: Pengguna dapat melihat angka hasil lama setelah mengganti ROI, mask, atau kanal tanpa menyadari hasil tersebut sudah **stale** (kedaluwarsa).
- **Fix**: Tambahkan pelacakan status per fase (`IDLE` / `VALID` / `STALE`) pada strip navigasi fase di header/tab dan tandai fase terdampak sebagai `Stale` setiap kali ROI, mask, layer, atau kanal diubah.
- **Verify**: Jalankan analisis → ubah ROI atau kanal → pastikan indikator berubah menjadi `Stale (perlu hitung ulang)` hingga dihitung kembali.

### [MAJOR] F-04: Grafik Ilmiah Belum Memiliki Label Sumbu Eksplisit, Skala Penuh, dan Hover Tooltip Nilai
- **Evidence**: `src/hilalone/gui/quantitative/quantitative_charts.py` (`PhotometricHistogramChart`, `ThicknessProfileChart`, `CurvatureResidualChart`).
- **Impact**: Peneliti tidak dapat membaca nilai numerik pasti saat mengarahkan kursor ke grafik histogram, ketebalan, maupun kelengkungan/residual, serta tidak ada judul sumbu Y dengan satuan yang jelas.
- **Fix**: Tambahkan `setMouseTracking(True)` + hover crosshair & tooltip nilai presisi pada ketiga grafik, tambahkan label sumbu X/Y dengan satuan (`Intensitas`, `Densitas`, `Posisi Busur (px)`, `Ketebalan (px)`, `|κ| (1/unit)`, `Residual`), serta tombol/klik-ganda reset view.
- **Verify**: Arahkan mouse ke masing-masing grafik pada data uji dan pastikan pembacaan nilai muncul akurat tanpa flicker.

---

## MODERATE

### [MODERATE] F-05: Card Soup & Border Berlebihan pada Panel Hasil Phase 1 & Phase 3
- **Evidence**: `quantitative_window.py` (`_make_kpi_card` membentuk 4 `QFrame#kpiCard` terpisah dengan border/radius di dalam scroll area, plus `QGroupBox` bersarang).
- **Impact**: Memakan tinggi vertikal di layar `1366×768` dan menimbulkan kebisingan visual (*card soup* menurut audit Design Slop).
- **Fix**: Ganti 4 kartu terpisah Phase 1 dengan satu **strip metrik ilmiah rata** berbatas hairline `1px` dan angka monospasi (`Consolas`/`Cascadia Mono`), serta ratakan kontainer bersarang.
- **Verify**: Bandingkan kepadatan dan keterbacaan `before/` vs `after/` pada `1366×768`.

### [MODERATE] F-06: Operasi Destruktif (`Reset ROI`) Tanpa Konfirmasi & Undo Tidak Mencakup Koreksi Mask Brush
- **Evidence**: `quantitative_window.py` (`_reset_all_roi`, `_on_mask_stroke`).
- **Impact**: Satu klik tak sengaja pada `Reset ROI` langsung menghapus seluruh ROI; koreksi kuas manual yang keliru tidak bisa di-Undo dengan `Ctrl+Z`.
- **Fix**: Tambahkan dialog konfirmasi singkat saat `Reset ROI` (jika ROI tidak kosong & tidak dalam pytest), serta tambahkan stack Undo/Redo untuk `_manual_mask` agar `Ctrl+Z`/`Ctrl+Y` bekerja konsisten.
- **Verify**: Uji `Ctrl+Z` setelah melukis dengan `Mask Brush` dan uji konfirmasi `Reset ROI`.

### [MODERATE] F-07: Tidak Ada Shortcut Keyboard Standar (`Ctrl+Z`, `Ctrl+Y`, `F`, `Escape`, `Delete`) & Panel Kanan Belum Bisa Di-Collapse
- **Evidence**: `quantitative_window.py` & `quantitative_canvas.py`.
- **Impact**: Menggambar poligon tidak bisa dibatalkan dengan `Escape`; pengguna pada layar `1280×720` tidak bisa menyembunyikan panel kanan sementara untuk memaksimalkan ruang viewer.
- **Fix**: Implementasikan shortcut `Escape` (batal poligon/kembali ke Pan), `F` (Fit), `Ctrl+Z` (Undo), `Ctrl+Y` (Redo), `Delete` (hapus ROI terpilih di list), serta tombol toggle collapse panel kanan.
- **Verify**: Uji seluruh shortcut dalam test otomatis `tests/test_quantitative_ui_audit.py`.

---

## MINOR

### [MINOR] F-08: Baris 11 Checkbox Overlay di Bawah Canvas Terlalu Padat & Belum Ada Legenda Ringkas di Canvas
- **Evidence**: `quantitative_window.py` (`ov_row`) & `quantitative_canvas.py`.
- **Impact**: Pada lebar `1280px`, 11 checkbox teks rawan terpotong; saat ROI + Mask + Centerline + 180° Ref aktif bersamaan, pengguna baru perlu melihat arti warna tiap garis.
- **Fix**: Ubah baris overlay menjadi deretan tombol ikon/teks ringkas bergrup dengan tooltip lengkap + tampilkan legenda kecil semi-transparan di sudut kanan atas canvas saat overlay aktif.
- **Verify**: Periksa `after/` pada `1280×720` dan `1366×768` pada Standard Dark dan Night Vision Red.
