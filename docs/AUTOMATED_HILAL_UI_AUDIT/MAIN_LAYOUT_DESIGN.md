# ARCHITECTURAL REDESIGN NOTES — Layout, Right Panel, Metadata, Histogram & Curves

## 1. Main Layout & Right Panel (`main_window.py`)
- Margin root dipadatkan (`8, 4, 8, 4`, spacing `4`), proporsi splitter `[1000, 340]` (~74% Image Viewer / ~26% Right Panel).
- Tombol utama dipadatkan menjadi `Mulai Proses` (`30px`) + `Cancel` (`30px`) dengan progress bar ramping `6px` tanpa teks berlebihan.
- `acc_nested_preview` disembunyikan dari Right Panel dan fungsinya dipindahkan ke `preview_layer_button` di Viewer Toolbar.

## 2. Metadata Property Inspector (`info_dialog.py`)
- Ukuran ringkas `660×440` (resizable, minimum `520×320`).
- Header 1 baris + kotak pencarian `Cari metadata...` (`search_input`) dengan live filtering lintas kolom.
- Sidebar kiri `128px` dengan 5 kategori: `Semua`, `File & Citra`, `Sensor`, `FITS / Header`, `Catatan`.
- Daftar properti kanan borderless tanpa nomor baris (`verticalHeader().setVisible(False)`, `setShowGrid(False)`), garis pemisah horizontal halus, dan proteksi mutlak terhadap keyword struktural FITS (`SIMPLE`, `BITPIX`, `NAXIS*`, dll.).
- 5 tombol aksi ringkas icon-only (`Copy Selected`, `Copy All`, `Edit`, `Add`, `Delete`) + indikator jumlah properti + tombol `Tutup`.

## 3. Histogram Panel (`histogram_window.py`)
- Layout horizontal 72% kanvas grafik + 28% statistik tabular monospaced (`Min`, `Max`, `Mean`, `Median`, `Std Dev`, `Pixels`, `Zero px`, `Saturated`, `P1%`, `P99%`).
- Tombol ekspor `PNG` & `CSV` sejajar dalam satu baris ringkas di bawah statistik.
- Mendukung mode `Linear`/`Log`, `Bins`, `Kanal`, `Filled`/`Line`, dan crosshair hover readout.

## 4. Curves Panel (`curves_window.py`)
- Header 1 baris `KURVA` + nama target citra.
- 4 tombol preset besar digantikan 1 dropdown `Preset Kurva ▼` (`Linear`, `S-Curve`, `Shadow Lift`, `Highlight Compress`).
- Opsi `RGB (Semua Kanal)` otomatis disembunyikan saat citra bertipe Mono (2D).
- Tombol footer `Terapkan`, `Reset`, `Tutup` proporsional tanpa terpotong pada lebar panel kanan `268–300 px`.
