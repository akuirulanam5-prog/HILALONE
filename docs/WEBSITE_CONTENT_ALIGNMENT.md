# Penyelarasan Konten Website HILALONE (`WEBSITE_CONTENT_ALIGNMENT.md`)

Audit kesesuaian antara source code website aktual di `website/src/data/hilaloneData.ts` + `website/src/data/siteConfig.ts` terhadap aplikasi HILALONE terkini (`v1.1.3`) dan `README.md` baru.

> **Catatan**: Sesuai arahan, file source website (`website/src/...`) **tidak diubah** pada tahap ini. Dokumen ini menjadi acuan pembaruan konten website.

---

## 1. Konten Website yang Masih Sesuai
- Identitas produk (`HILALONE — Automated Hilal Image Processing`), versi `1.1.3`, tagline ilmiah *"Enhance the Signal, Never Invent the Signal"*.
- Prinsip *Read-Only Source*, representasi internal `float32 linear`, pemisahan *Scientific Master (Linear)* dan *Display Preview*, serta mode **Standard Dark** & **Night Vision Red**.
- Penjelasan dasar Stacking tanpa alignment/warping paksa, Flat-Field Calibration opsional, dan dukungan format FITS/TIFF/PNG/JPEG/BMP/Video/SER/RAW (dengan catatan RAW parsial).
- Informasi rilis installer Windows (`HILALONE_Setup_v1.1.3.exe`), tautan GitHub, dan FAQ umum mengenai kegunaan stacking/flat/FITS.

---

## 2. Konten Website yang Sudah Usang / Tidak Akurat
1. **`HERO_HIGHLIGHTS` (`hilaloneData.ts:L97`)**: masih menampilkan `Profil Otomatis: Basic · Medium · High`. Di aplikasi saat ini, hanya **`BASIC`** yang digunakan sebagai workflow pemrosesan utama.
2. **`ABOUT_PILLARS` (`hilaloneData.ts:L124`) & `WORKFLOW_STEPS` (`hilaloneData.ts:L463`)**: masih menyebut tiga profil pemrosesan (*Basic, Medium, High*) dan algoritma *Sigma-Clipped* / *Quality-Weighted Stacking* seolah dapat dipilih pengguna di UI utama.
3. **`ROADMAP_STAGES` (`hilaloneData.ts:L570-L599`)**:
   - **MVP 2.0** (*Pengukuran SNR, profil intensitas, fotometri*) masih dilabeli **`Planned (Direncanakan)`**, padahal **Quantitative Hilal Analysis Phase 1–3** sudah diimplementasikan di aplikasi.
   - **MVP 3.0** (*Deteksi kandidat sabit hilal*) masih dilabeli **`Planned (Direncanakan)`** dan menyebut *"Catatan: Belum tersedia di v1.1.3"*, padahal **AHD (ALPHA — YOLO11n Exp 3)** sudah tersedia di aplikasi (meskipun berstatus ALPHA dan tetap memerlukan verifikasi manusia).
4. **`FAQ_ITEMS` (`hilaloneData.ts:L691-L695`)**: menjawab bahwa fitur analisis pengukuran dan bantuan deteksi hilal *"masih berada dalam tahap rencana pengembangan dan belum tersedia"*.
5. **`TECH_SPECS` (`hilaloneData.ts:L636`)**: menyebut log runtime & preferensi hanya ditulis ke `%LOCALAPPDATA%\HILALONE`, belum mencerminkan sistem baru di mana **hasil ekspor dan session log otomatis diarahkan ke folder sumber aktif**.
6. **Daftar Fitur & Pustaka (`TECH_SPECS`)**: belum mencantumkan **Ultralytics / PyTorch / OpenCV / SciPy / scikit-image** yang kini menjadi bagian dari runtime AHD dan Quantitative Analysis.

---

## 3. Fitur Aktif yang Belum Tercantum di Website
- **Automatic Hilal Detection (AHD ALPHA)**: Deteksi kandidat sabit berbasis `YOLO11n` (*Standard Scan*, *Deep Scan TTA*, *confidence threshold*, *overlay*).
- **Quantitative Hilal Analysis (Phase 1–3)**: Fotometri & SNR (Phase 1), Segmentasi & Morfometri (Phase 2), Geometri Lingkaran/Elips & Kelengkungan (Phase 3).
- **Curves Adjustment**: Editor kurva PCHIP interaktif (RGB/Luminance & per-kanal R/G/B).
- **Source-Based Unified Output Directory System**: Penyimpanan otomatis hasil ekspor & session log ke folder citra/video sumber aktif + menu *Buka Folder Sumber & Hasil*.
- **Metadata Editor dalam Sesi & Pengoptimalan Startup Cepat**.

---

## 4. Daftar Informasi yang Harus Dihapus / Diperbarui

| Bagian Website | Tindakan |
|---|---|
| `HERO_HIGHLIGHTS` ("Basic · Medium · High") | **Perbarui** menjadi `Workflow Utama: BASIC` |
| `ABOUT_PILLARS` & `WORKFLOW_STEPS` (3 profil & stacking bertingkat) | **Perbarui** agar menjelaskan `BASIC` sebagai workflow pemrosesan utama |
| `ROADMAP_STAGES` (MVP 2.0 & MVP 3.0 berstatus "Planned / Belum tersedia") | **Perbarui** menjadi *Implemented (Uji Sintetis)* untuk Quantitative Phase 1–3 dan *ALPHA (Under Development)* untuk AHD |
| `FAQ_ITEMS` (`auto-visibility`) | **Perbarui**: jelaskan bahwa bantuan deteksi AHD (ALPHA) sudah tersedia sebagai prediksi kandidat, namun **tidak** menggantikan penentuan visibilitas oleh manusia |
| `TECH_SPECS` (Storage & Runtime Libraries) | **Perbarui**: tambahkan `Source-Based Output Storage` dan pustaka `SciPy`, `scikit-image`, `PyTorch`, `Ultralytics`, `OpenCV` |
| `FEATURES` & `PreviewGallerySection` | **Tambahkan** kartu fitur & tangkapan layar terbaru untuk AHD, Curves, Quantitative Phase 1–3, dan toolbar atas baru |

---

## 5. Rekomendasi Teks Pengganti Berbasis `README.md`

- **Hero Highlight**:
  `Workflow Pemrosesan: BASIC (Deterministik & Ilmiah)`
- **Deskripsi Pemrosesan**:
  *"HILALONE menggunakan satu alur pemrosesan utama `BASIC` yang ringkas dan deterministik—mencakup validasi sequence, kalibrasi Flat-Field opsional, mean stacking tanpa alignment paksa, ekstraksi latar, CLAHE luminance-aware, dan peregangan tampilan yang terpisah dari data linear `float32`."*
- **Deskripsi AHD & Quantitative Analysis**:
  *"Dilengkapi Automatic Hilal Detection (AHD ALPHA berbasis YOLO11n) untuk menandai kandidat objek sabit serta workspace Quantitative Hilal Analysis (Phase 1–3) untuk pengukuran fotometri, morfologi, dan kelengkungan geometri—dengan seluruh skor AI bersifat prediktif dan tetap diverifikasi manusia."*
- **Deskripsi Penyimpanan**:
  *"Seluruh hasil ekspor (FITS/TIFF linear, PNG visual, snapshot, histogram, laporan kuantitatif) dan log sesi otomatis diarahkan langsung ke folder tempat berkas citra atau video sumber dibuka."*
