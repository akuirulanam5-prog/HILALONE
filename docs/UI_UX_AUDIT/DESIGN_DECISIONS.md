# DESIGN_DECISIONS — Keputusan Desain & Alasan Teknis

1. **Icon Registry Terpusat Berbasis SVG Lokal (`src/hilalone/resources/icons/` + `icon_registry.py`)**
   - *Alasan*: Menjamin satu keluarga ikon konsisten, tajam pada Windows High-DPI (`100%/125%/150%`), mudah diwarnai ulang untuk *Standard Dark* & *Night Vision Red* melalui `QSvgRenderer`, dan 100% aman saat dibundel PyInstaller (`sys._MEIPASS`).
2. **Pemisahan Toolbar Menjadi 2 Grup Logis (Navigasi Viewer + Alat Fase Kontekstual)**
   - *Alasan*: Mengurangi 20 tombol teks panjang menjadi 1 baris ikon bersih yang adaptif terhadap fase aktif (`Phase 1` menampilkan alat ROI, `Phase 2` menampilkan alat Mask & Endpoint, `Phase 3` menampilkan pintasan overlay & fitting), sehingga pengguna tidak kewalahan.
3. **Penggantian 4 KPI Card Soup Phase 1 Menjadi Strip Metrik Hairline + Tabel**
   - *Alasan*: Mengikuti prinsip *Design Slop* (`DELETE → REDUCE → RECONCILE → RESTYLE`) agar informasi fotometri lebih padat, terbaca cepat di `1366×768`, dan memberi lebih banyak ruang vertikal untuk Histogram & Tabel Region.
4. **Status Fase Eksplisit (`IDLE` / `VALID` / `STALE`)**
   - *Alasan*: Mencegah kesalahan interpretasi ilmiah ketika pengguna mengubah ROI, mask, layer, atau kanal tetapi lupa menekan tombol Hitung ulang.
5. **Grafik Interaktif Native `QPainter` Dengan Hover Readout & Axis Labels**
   - *Alasan*: Tetap ringan (0 overhead Matplotlib GUI backend, RAM rendah, respons instan di CPU-only) namun memenuhi standar visualisasi ilmiah (judul, sumbu + satuan, legenda non-overlapping, hover nilai presisi, klik profil ketebalan → sorot irisan di canvas).
6. **Tidak Mengubah Rumus/Engine Phase 1–3**
   - *Alasan*: Seluruh perubahan difokuskan pada lapisan presentasi, interaksi, aksesibilitas, dan integritas tampilan agar hasil numerik yang sudah lulus 29/29 uji matematis tetap 100% identik.
