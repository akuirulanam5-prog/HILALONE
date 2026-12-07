import { siteConfig } from "./siteConfig";

export type VerificationStatus = "TERUJI" | "PARSIAL" | "DIRENCANAKAN";

export type FeatureCategory =
  | "Semua"
  | "Input & Sequence"
  | "Kalibrasi & Stacking"
  | "Background & Stretch"
  | "Analisis, Log & Ekspor";

export interface FeatureItem {
  readonly id: string;
  readonly name: string;
  readonly category: Exclude<FeatureCategory, "Semua">;
  readonly iconName:
    | "Files"
    | "FileCode2"
    | "Image"
    | "Camera"
    | "Film"
    | "Images"
    | "FolderOpen"
    | "ListChecks"
    | "Info"
    | "Sparkles"
    | "SlidersHorizontal"
    | "Layers"
    | "Gauge"
    | "ScanLine"
    | "Contrast"
    | "BarChart3"
    | "Activity"
    | "Terminal"
    | "FileOutput"
    | "Moon";
  readonly description: string;
  readonly benefit: string;
  readonly status: VerificationStatus;
  readonly statusNote?: string;
}

export interface ScreenshotItem {
  readonly id: string;
  readonly title: string;
  readonly category: string;
  readonly src1600: string;
  readonly src800: string;
  readonly alt: string;
  readonly caption: string;
  readonly isSyntheticSample: boolean;
}

export interface WorkflowStep {
  readonly stepNumber: string;
  readonly code: string;
  readonly title: string;
  readonly modeTag: "Wajib" | "Multi-Frame / Video / SER" | "Opsional";
  readonly summary: string;
  readonly technicalDetail: string;
  readonly outputs: string;
}

export interface IntegrityLayer {
  readonly code: string;
  readonly title: string;
  readonly dtype: string;
  readonly role: string;
  readonly guarantee: string;
}

export interface RoadmapStage {
  readonly id: string;
  readonly stage: string;
  readonly title: string;
  readonly statusLabel: string;
  readonly statusKind: "active" | "planned";
  readonly summary: string;
  readonly items: readonly { label: string; badge: string }[];
}

export interface TechSpecRow {
  readonly category: string;
  readonly parameter: string;
  readonly detail: string;
  readonly verificationTag: string;
}

export interface FaqItem {
  readonly id: string;
  readonly question: string;
  readonly answer: string;
}

export const HERO_HIGHLIGHTS = [
  { label: "Workflow Utama", value: "BASIC (Deterministik)" },
  { label: "Analisis Kuantitatif", value: "Phase 1 · 2 · 3" },
  { label: "Deteksi Kandidat", value: "AHD ALPHA (YOLO11n)" },
  { label: "Penyimpanan Output", value: "Folder Sumber Aktif" },
] as const;

export const HERO_PILLARS = [
  {
    id: "readonly",
    title: "Sumber Read-Only & float32",
    summary: "Berkas observasi dibuka baca-saja, diproses float32 linear penuh, dan seluruh hasil/log diarahkan ke folder sumber.",
  },
  {
    id: "no-align",
    title: "Workflow BASIC Tanpa Alignment Paksa",
    summary: "Validasi ukuran serta kanal mono/RGB dan mean stacking deterministik tanpa warping geometris.",
  },
  {
    id: "split-output",
    title: "Quantitative Phase 1–3 & AHD ALPHA",
    summary: "Integrasi pengukuran fotometri, morfometri, geometri kelengkungan, serta deteksi kandidat AI opsional.",
  },
] as const;

export const ABOUT_PILLARS = [
  {
    title: "Reproducibility (BASIC Workflow)",
    description:
      "Alur pemrosesan utama disederhanakan ke satu metode BASIC yang konsisten, dilengkapi riwayat parameter dan session log otomatis di folder sumber.",
  },
  {
    title: "Data Integrity",
    description:
      "Berkas sumber selalu dibuka dalam mode baca-saja (read-only), dilindungi proteksi anti-overwrite dan penulisan atomik, tanpa memodifikasi citra asli.",
  },
  {
    title: "Quantitative Analysis Phase 1–3",
    description:
      "Menyediakan pengukuran fotometri (SNR/CNR), segmentasi & profil ketebalan morfometri, serta circle/ellipse fitting dan analisis kelengkungan.",
  },
  {
    title: "Astronomical Inspection & AHD",
    description:
      "Dilengkapi Histogram, Curves Adjustment PCHIP per-kanal, Metadata Inspector 5 kategori, AHD ALPHA (YOLO11n), serta tema Night Vision Red.",
  },
] as const;

export const FEATURE_CATEGORIES: readonly FeatureCategory[] = [
  "Semua",
  "Input & Sequence",
  "Kalibrasi & Stacking",
  "Background & Stretch",
  "Analisis, Log & Ekspor",
];

export const FEATURES: readonly FeatureItem[] = [
  {
    id: "multi-format-input",
    name: "Multi-Format Image Input",
    category: "Input & Sequence",
    iconName: "Files",
    description: "Arsitektur adapter terpadu untuk PNG, JPEG, BMP, TIFF, FITS, RAW kamera, Video, dan SER dalam satu alur kerja.",
    benefit: "Memudahkan pengamat membuka berbagai hasil rekaman teleskop maupun kamera tanpa konversi manual.",
    status: "TERUJI",
  },
  {
    id: "fits-reader",
    name: "FITS Reader & Multi-HDU",
    category: "Input & Sequence",
    iconName: "FileCode2",
    description: "Membaca citra FITS (.fit, .fits, .fts) via Astropy lengkap dengan pemilihan HDU gambar dan pembacaan header FITS.",
    benefit: "Menjaga nilai intensitas asli sensor astronomi serta metadata instrumen dan eksposur.",
    status: "TERUJI",
  },
  {
    id: "tiff-reader",
    name: "TIFF Reader (Float/16-bit)",
    category: "Input & Sequence",
    iconName: "Image",
    description: "Menggunakan tifffile untuk membaca TIFF mono/RGB 8, 16, dan 32-bit float termasuk pemilihan halaman pada multi-page TIFF.",
    benefit: "Menghindari kuantisasi paksa ke 8-bit sehingga rentang dinamis citra linear tetap terjaga.",
    status: "TERUJI",
  },
  {
    id: "raw-reader",
    name: "Camera RAW Reader",
    category: "Input & Sequence",
    iconName: "Camera",
    description: "Adapter rawpy (LibRaw) untuk CR2, CR3, NEF, ARW, DNG, ORF, RAF, RW2, PEF, dan SRW dalam mode linear tanpa auto-brightness.",
    benefit: "Membaca sinyal mentah kamera dengan gamma=(1, 1) dan pemisahan data sensor dari preview.",
    status: "PARSIAL",
    statusNote: "LibRaw (0.22.1) terbundel & lolos uji mock/error, belum diuji langsung dengan berkas RAW kamera asli.",
  },
  {
    id: "video-ser-reader",
    name: "Video & SER Reader",
    category: "Input & Sequence",
    iconName: "Film",
    description: "Ekstraksi frame streaming dari MP4, MOV, dan AVI melalui PyAV terbundel, serta pembacaan format astronomi SER (.ser).",
    benefit: "Memungkinkan pengolahan rekaman video planet/bulan berdurasi panjang tanpa memasang FFmpeg terpisah.",
    status: "TERUJI",
  },
  {
    id: "multiple-images",
    name: "Multiple Images Sequence",
    category: "Input & Sequence",
    iconName: "Images",
    description: "Memuat banyak berkas gambar sekaligus menjadi satu sequence tervalidasi dalam memori terkendali.",
    benefit: "Mempercepat penggabungan burst foto pengamatan hilal menjadi satu sesi stacking.",
    status: "TERUJI",
  },
  {
    id: "folder-sequence",
    name: "Folder Sequence",
    category: "Input & Sequence",
    iconName: "FolderOpen",
    description: "Memindai seluruh berkas citra kompatibel di dalam satu direktori dengan pengurutan natural maupun waktu.",
    benefit: "Praktis saat mengelola puluhan hingga ratusan frame dari sesi akuisisi lapangan.",
    status: "TERUJI",
  },
  {
    id: "frame-list-selection",
    name: "Frame List & Selection",
    category: "Input & Sequence",
    iconName: "ListChecks",
    description: "Menampilkan daftar frame lengkap dengan status Kompatibel, Inkompatibel, atau Error serta kotak centang seleksi.",
    benefit: "Pengguna tetap memegang kendali penuh atas frame mana yang disertakan atau dikecualikan.",
    status: "TERUJI",
  },
  {
    id: "image-information",
    name: "Image & Sensor Information",
    category: "Input & Sequence",
    iconName: "Info",
    description: "Panel sidebar dimensi, kanal (mono tetap mono, RGB tetap RGB), bit-depth, orientasi, serta dialog inspeksi/editor header FITS.",
    benefit: "Memverifikasi konsistensi tipe data sumber sebelum menjalankan pemrosesan.",
    status: "TERUJI",
  },
  {
    id: "flat-calibration",
    name: "Optional Flat Calibration",
    category: "Kalibrasi & Stacking",
    iconName: "Sparkles",
    description: "Kalibrasi flat-field opsional menggunakan normalisasi median dan proteksi pembagian nol setelah cek kecocokan dimensi/kanal.",
    benefit: "Mengoreksi vignetting optik dan noda debu sensor tanpa mengubah data tanpa master flat.",
    status: "TERUJI",
  },
  {
    id: "master-flat",
    name: "Single & Sequence Master Flat",
    category: "Kalibrasi & Stacking",
    iconName: "SlidersHorizontal",
    description: "Mendukung pemuatan single master flat maupun pembuatan master flat dari kumpulan foto, folder, video, atau berkas SER.",
    benefit: "Fleksibel menyesuaikan workflow pengambilan frame flat di lapangan.",
    status: "TERUJI",
  },
  {
    id: "image-stacking",
    name: "Automatic Image Stacking",
    category: "Kalibrasi & Stacking",
    iconName: "Layers",
    description: "Mean, Sigma-Clipped Mean, dan Quality-Weighted Robust stacking per-strip tanpa warping atau alignment geometris otomatis.",
    benefit: "Menurunkan derau acak latar langit sambil menolak sequence campuran mono/RGB secara eksplisit.",
    status: "TERUJI",
  },
  {
    id: "profiles",
    name: "Basic, Medium, High Profile",
    category: "Kalibrasi & Stacking",
    iconName: "Gauge",
    description: "Tiga profil terpadu dengan parameter stacking, background, enhancement, dan stretch yang terstruktur beserta catatan risikonya.",
    benefit: "Pemula cukup memilih satu profil tanpa menyetel puluhan angka secara manual.",
    status: "TERUJI",
  },
  {
    id: "background-extraction",
    name: "Background Extraction",
    category: "Background & Stretch",
    iconName: "ScanLine",
    description: "Polinomial Derajat 1/2, Thin Plate Spline RBF, dan Auto Robust Mesh RBF dengan Protected ROI dan peringatan anti-overcorrection.",
    benefit: "Meredam gradien langit senja tanpa menyerap sabit hilal yang redup.",
    status: "TERUJI",
  },
  {
    id: "image-enhancement",
    name: "Luminance-Aware Enhancement",
    category: "Background & Stretch",
    iconName: "Contrast",
    description: "Engine CLAHE terbatas/adaptif yang menghitung penyesuaian pada kanal luminans RGB tanpa denoise, smoothing, atau sharpening otomatis.",
    benefit: "Meningkatkan kontras struktur redup sambil mempertahankan keseimbangan warna asli.",
    status: "TERUJI",
  },
  {
    id: "histogram-transformation",
    name: "Histogram Transformation",
    category: "Background & Stretch",
    iconName: "Activity",
    description: "Peregangan Linear + MTF, Asinh + MTF, Adaptive Asinh + MTF, serta GHS + MTF khusus cabang tampilan.",
    benefit: "Membuat sinyal redup di atas latar langit tampak jelas di layar tanpa menyentuh master linear.",
    status: "TERUJI",
  },
  {
    id: "histogram-window",
    name: "Histogram Window & Statistics",
    category: "Analisis, Log & Ekspor",
    iconName: "BarChart3",
    description: "Grafik histogram Linear & Logarithmic dengan zoom, pilihan bins, statistik Min/Max/Mean/Median/StdDev/Percentile, serta ekspor PNG/CSV.",
    benefit: "Membantu mengevaluasi distribusi sinyal, latar langit, dan potensi saturasi piksel.",
    status: "TERUJI",
  },
  {
    id: "console-log",
    name: "Scientific Console & Processing Log",
    category: "Analisis, Log & Ekspor",
    iconName: "Terminal",
    description: "Sistem log ilmiah terpusat (Run ID & Session ID) dengan mode Detail Normal/Verbose/Debug, format durasi standar (Duration: 0.00 s), serta penyimpanan permanen (.log & .jsonl) dan ekspor otomatis ke folder sumber citra.",
    benefit: "Menjaga transparansi setiap tahap pemrosesan ilmiah dan mempermudah audit parameter maupun pelacakan galat.",
    status: "TERUJI",
  },
  {
    id: "scientific-export",
    name: "Scientific Export & Report v2.0",
    category: "Analisis, Log & Ekspor",
    iconName: "FileOutput",
    description: "Menyimpan master linear (.fits/.tif float32) terpisah dari hasil visual (.png) disertai Scientific Processing Report Schema v2.0 (*_processing_report.json) yang merekam timeline interaksi, idle interval, dan transaksi penyimpanan.",
    benefit: "Melindungi keaslian data ilmiah dengan rekam jejak penelitian lengkap dari Open Image hingga foto tersimpan.",
    status: "TERUJI",
  },
  {
    id: "curves-adjustment",
    name: "Curves Adjustment (PCHIP)",
    category: "Analisis, Log & Ekspor",
    iconName: "SlidersHorizontal",
    description: "Editor kurva interaktif PCHIP untuk RGB/Luminance serta kanal Red, Green, Blue terpisah dengan preset bawaan (Linear, S-Curve, Shadow Lift, Highlight Compress).",
    benefit: "Memberi kontrol visual presisi tinggi pada tampilan sabit tanpa memodifikasi master linear.",
    status: "TERUJI",
  },
  {
    id: "ahd-alpha",
    name: "Automatic Hilal Detection (AHD — ALPHA)",
    category: "Analisis, Log & Ekspor",
    iconName: "Sparkles",
    description: "Deteksi kandidat sabit opsional berbasis YOLO11n (Standard Scan & Deep Scan TTA, lazy-loaded, CPU-ready) dengan preset confidence dan bounding box overlay.",
    benefit: "Membantu peninjauan awal kandidat sabit secara cepat; skor bersifat prediktif dan tetap diverifikasi manusia.",
    status: "PARSIAL",
    statusNote: "Status ALPHA — bukan penentu visibilitas astronomis mandiri.",
  },
  {
    id: "quantitative-analysis",
    name: "Quantitative Hilal Analysis (Phase 1–3)",
    category: "Analisis, Log & Ekspor",
    iconName: "Gauge",
    description: "Workspace kuantitatif untuk Photometry (SNR/CNR), Morphometry (segmentasi, centerline, ketebalan), dan Geometry (circle/ellipse fit, chord, sagitta, kelengkungan) dengan ekspor CSV/JSON/PNG/SVG.",
    benefit: "Menyediakan bukti numerik dan geometris terukur dari struktur sabit pada ROI citra.",
    status: "TERUJI",
  },
  {
    id: "night-vision-red",
    name: "Night Vision Red & Source-Based Storage",
    category: "Analisis, Log & Ekspor",
    iconName: "Moon",
    description: "Tema merah astronomi tersinkron sampai title bar Windows DWM, serta sistem penyimpanan terpusat yang mengarahkan semua ekspor dan session log ke folder berkas sumber aktif.",
    benefit: "Nyaman untuk pengamatan malam dan menghilangkan pencarian folder berulang kali saat menyimpan hasil.",
    status: "TERUJI",
  },
];

export const SCREENSHOTS: readonly ScreenshotItem[] = [
  {
    id: "real-01-welcome-dark",
    title: "Tampilan Awal (Standard Dark)",
    category: "Antarmuka Utama",
    src1600: "/images/product/real-01-welcome-dark.webp",
    src800: "/images/product/real-01-welcome-dark.webp",
    alt: "Tampilan awal HILALONE v1.2.0 mode Standard Dark dengan logo resmi, toolbar atas 8 ikon HD, dan panel kontrol kanan.",
    caption:
      "Kondisi awal HILALONE v1.2.0 (Standard Dark): toolbar atas 8 ikon terkelompok, Image Viewer dengan toolbar bawah, dan panel kontrol BASIC.",
    isSyntheticSample: false,
  },
  {
    id: "real-02-sequence-flat",
    title: "Sequence 300 Frame & Kalibrasi Flat-Field",
    category: "Input & Kalibrasi",
    src1600: "/images/product/real-02-sequence-flat.webp",
    src800: "/images/product/real-02-sequence-flat.webp",
    alt: "Sequence video moon.avi (300 frame kompatibel) dan Master Flat flat.avi (300 frame kompatibel) siap diproses di HILALONE v1.2.0.",
    caption:
      "Sequence 300 frame moon.avi (1280×960 px) bersama Master Flat flat.avi (300 frame) yang tervalidasi KOMPATIBEL sebelum pemrosesan.",
    isSyntheticSample: false,
  },
  {
    id: "real-03-processing-result",
    title: "Hasil Pemrosesan Otomatis (BASIC)",
    category: "Pipeline BASIC",
    src1600: "/images/product/real-03-processing-result.webp",
    src800: "/images/product/real-03-processing-result.webp",
    alt: "Hasil pemrosesan otomatis profil BASIC pada 300 frame moon.avi di HILALONE v1.2.0 yang menampakkan sabit hilal tipis.",
    caption:
      "Hasil pemrosesan otomatis BASIC (300 frame digabungkan, Flat-Field, Background Extraction, CLAHE, dan stretch MTF) pada moon.avi.",
    isSyntheticSample: false,
  },
  {
    id: "real-04-ahd-detection",
    title: "Automatic Hilal Detection (AHD — 75.5%)",
    category: "Deteksi AHD",
    src1600: "/images/product/real-04-ahd-detection.webp",
    src800: "/images/product/real-04-ahd-detection.webp",
    alt: "Overlay bounding box Automatic Hilal Detection (AHD Deep Scan) mendeteksi kandidat Hilal 75.5% pada hasil moon.avi di CPU.",
    caption:
      "AHD (YOLO11n Deep Scan) mendeteksi 1 kandidat Hilal dengan skor confidence 75.5% di CPU — verifikasi manusia tetap diperlukan.",
    isSyntheticSample: false,
  },
  {
    id: "real-05-histogram-linear",
    title: "Histogram & Statistik Citra (Skala Linear)",
    category: "Histogram",
    src1600: "/images/product/real-05-histogram-linear.webp",
    src800: "/images/product/real-05-histogram-linear.webp",
    alt: "Jendela Histogram HILALONE v1.2.0 menampilkan kurva distribusi intensitas skala Linear beserta statistik Min, Max, Mean, Median, dan Std Dev.",
    caption:
      "Jendela Histogram skala Linear pada moon.avi (1,228,800 piksel) lengkap dengan statistik citra dan tombol ekspor PNG/CSV.",
    isSyntheticSample: false,
  },
  {
    id: "real-06-histogram-log",
    title: "Histogram & Statistik Citra (Skala Logaritmik)",
    category: "Histogram",
    src1600: "/images/product/real-06-histogram-log.webp",
    src800: "/images/product/real-06-histogram-log.webp",
    alt: "Jendela Histogram HILALONE v1.2.0 menampilkan kurva distribusi intensitas skala Logaritmik pada moon.avi.",
    caption:
      "Jendela Histogram skala Logaritmik [Log(Piksel + 1)] untuk inspeksi ekor distribusi intensitas sabit dan latar langit.",
    isSyntheticSample: false,
  },
  {
    id: "real-07-curves-editor",
    title: "Curves Adjustment (PCHIP — S-Curve)",
    category: "Kurva PCHIP",
    src1600: "/images/product/real-07-curves-editor.webp",
    src800: "/images/product/real-07-curves-editor.webp",
    alt: "Editor Kurva HILALONE v1.2.0 menampilkan preset S-Curve (Kontras Sabit) pada kanal Luminance dengan Live Preview.",
    caption:
      "Editor Kurva PCHIP interaktif dengan preset S-Curve (Kontras Sabit), pemilihan mode kanal, dan Live Preview real-time.",
    isSyntheticSample: false,
  },
  {
    id: "real-08-metadata-inspector",
    title: "Informasi Citra / Metadata Inspector",
    category: "Metadata",
    src1600: "/images/product/real-08-metadata-inspector.webp",
    src800: "/images/product/real-08-metadata-inspector.webp",
    alt: "Dialog Informasi Citra HILALONE v1.2.0 menampilkan 15 properti metadata moon.avi dalam 5 kategori dengan pencarian cepat.",
    caption:
      "Metadata Inspector 5 kategori (File & Citra, Sensor, FITS/Header, Catatan) dengan kolom pencarian real-time dan salin clipboard.",
    isSyntheticSample: false,
  },
  {
    id: "real-quant-phase1",
    title: "Quantitative Phase 1 — Photometry (SNR 5.58 σ)",
    category: "Quantitative Analysis",
    src1600: "/images/product/real-quant-phase1-photometry.webp",
    src800: "/images/product/real-quant-phase1-photometry.webp",
    alt: "Hasil Phase 1 Photometry HILALONE v1.2.0 pada moon.avi dengan SNR Lokal 5.58 sigma, CNR 3.32, dan tabel statistik ROI.",
    caption:
      "Phase 1 Photometry pada data linear float32 moon.avi: SNR Lokal 5.58 σ, CNR 3.32, Net Flux 99.931, serta statistik Signal & Multi-BG.",
    isSyntheticSample: false,
  },
  {
    id: "real-quant-phase2",
    title: "Quantitative Phase 2 — Morphometry & Profil Ketebalan",
    category: "Quantitative Analysis",
    src1600: "/images/product/real-quant-phase2-morphometry.webp",
    src800: "/images/product/real-quant-phase2-morphometry.webp",
    alt: "Hasil Phase 2 Morphometry HILALONE v1.2.0 pada moon.avi dengan mask sabit, centerline A-B, Mask Area 13117 px2, dan grafik Profil Ketebalan.",
    caption:
      "Phase 2 Morphometry: mask sabit terverifikasi (13.117 px²), centerline ujung A–B, Max Feret 912,3 px, dan grafik Profil Ketebalan.",
    isSyntheticSample: false,
  },
  {
    id: "real-quant-phase3",
    title: "Quantitative Phase 3 — Geometry & Kelengkungan (90.83°)",
    category: "Quantitative Analysis",
    src1600: "/images/product/real-quant-phase3-geometry.webp",
    src800: "/images/product/real-quant-phase3-geometry.webp",
    alt: "Hasil Phase 3 Geometry HILALONE v1.2.0 pada moon.avi dengan Circle Fit EXCELLENT, sudut busur 90.83 derajat, radius 630.1 px, chord, sagitta, dan grafik kelengkungan.",
    caption:
      "Phase 3 Geometry 180°: Circle Fit EXCELLENT (NRMSE 0.0024), sudut busur 90.83°, Radius 630.1 px, chord/sagitta, dan grafik kelengkungan lokal.",
    isSyntheticSample: false,
  },
  {
    id: "real-10-welcome-night",
    title: "Night Vision Red Mode",
    category: "Night Vision Red",
    src1600: "/images/product/real-10-welcome-night.webp",
    src800: "/images/product/real-10-welcome-night.webp",
    alt: "Tampilan HILALONE v1.2.0 dalam tema Night Vision Red yang menyelaraskan seluruh panel, ikon, logo, dan title bar Windows.",
    caption:
      "Mode tema Night Vision Red untuk menjaga adaptasi gelap pengamat malam — seluruh ikon, logo, dan title bar Windows tersinkron penuh.",
    isSyntheticSample: false,
  },
];

export const WORKFLOW_STEPS: readonly WorkflowStep[] = [
  {
    stepNumber: "01",
    code: "IMAGE INPUT",
    title: "Pembacaan Sumber (Read-Only)",
    modeTag: "Wajib",
    summary: "Membaca FITS, TIFF, RAW kamera, PNG/JPEG, folder sequence, video (MP4/MOV/AVI), atau berkas SER.",
    technicalDetail:
      "Adapter memilih pembaca ilmiah yang tepat, mengonversi representasi internal ke float32 tanpa menimpa file sumber, dan menjaga kanal asli (mono tetap mono, RGB tetap RGB).",
    outputs: "original_data (float32) + ImageInfo + metadata EXIF/FITS/SER",
  },
  {
    stepNumber: "02",
    code: "SEQUENCE VALIDATION",
    title: "Validasi Kompatibilitas Sequence",
    modeTag: "Multi-Frame / Video / SER",
    summary: "Memeriksa kesamaan ukuran, orientasi, jumlah kanal, dan menolak sequence campuran mono/RGB.",
    technicalDetail:
      "Validation gate menolak pencampuran kanal mono dan RGB serta menandai frame bermasalah. Utilitas estimasi translasi FFT tersedia di modul validator, namun precheck posisi dinonaktifkan secara default di pipeline v1.x tanpa alignment otomatis.",
    outputs: "SequenceCompatibilityReport & indeks frame kompatibel",
  },
  {
    stepNumber: "03",
    code: "FRAME SELECTION",
    title: "Seleksi Daftar Frame",
    modeTag: "Multi-Frame / Video / SER",
    summary: "Pengguna meninjau status tiap frame dan dapat mengecualikan frame tertentu sebelum diproses.",
    technicalDetail:
      "Setiap frame yang dikecualikan baik manual maupun oleh validation gate dicatat eksplisit beserta alasannya; tidak ada frame yang hilang diam-diam.",
    outputs: "Daftar indeks frame tervalidasi & excluded_frame_indices",
  },
  {
    stepNumber: "04",
    code: "FLAT CALIBRATION",
    title: "Kalibrasi Master Flat",
    modeTag: "Opsional",
    summary: "Aktif hanya jika opsi Flat Calibration dicentang dan Master Flat kompatibel tersedia.",
    technicalDetail:
      "Memeriksa kecocokan dimensi dan kanal Master Flat saat operasi berlangsung, menormalkan flat dengan median, lalu membagi sinyal light dengan proteksi nilai mendekati nol. Tanpa dark/bias pada MVP 1.0.",
    outputs: "calibrated_data (float32) + FlatCalibrationReport",
  },
  {
    stepNumber: "05",
    code: "IMAGE STACKING",
    title: "Penumpukan Frame Otomatis",
    modeTag: "Multi-Frame / Video / SER",
    summary: "Menggabungkan frame terpilih tanpa transformasi geometris atau warping (dilewati pada Single Image).",
    technicalDetail:
      "Menjalankan Arithmetic Mean Stacking (workflow BASIC) secara bertahap per-strip hemat memori tanpa transformasi geometris atau warping.",
    outputs: "stacked_data (float32) + metrik kualitas frame",
  },
  {
    stepNumber: "06",
    code: "BACKGROUND EXTRACTION",
    title: "Engine 1 — Pemodelan Latar Langit",
    modeTag: "Wajib",
    summary: "Memodelkan dan mengurangkan gradien langit aditif secara terukur (I_linear - B_model).",
    technicalDetail:
      "Menggunakan Polinomial Derajat 1/2, Thin Plate Spline RBF, atau Auto Robust Mesh RBF. Sampel terang dan Wilayah Proteksi (Protected ROI) dikeluarkan dari fitting dengan safeguard peringatan anti-overcorrection.",
    outputs: "linear_result (float32) & background_model",
  },
  {
    stepNumber: "07",
    code: "IMAGE ENHANCEMENT",
    title: "Engine 2 — Peningkatan Kontras Terbatas",
    modeTag: "Wajib",
    summary: "Menjalankan CLAHE terkendali pada salinan turunan tanpa denoise, smoothing, atau sharpening otomatis.",
    technicalDetail:
      "Pada citra RGB, peningkatan kontras dihitung secara luminance-aware dan dipetakan ulang dengan menjaga rasio warna serta mencatat risiko clipping atau amplifikasi derau.",
    outputs: "enhanced_result (float32 turunan nonlinear)",
  },
  {
    stepNumber: "08",
    code: "HISTOGRAM TRANSFORMATION",
    title: "Engine 3 — Display Stretch",
    modeTag: "Wajib",
    summary: "Memetakan rentang dinamis ke tampilan [0.0, 1.0] menggunakan MTF, Asinh + MTF, atau GHS + MTF.",
    technicalDetail:
      "Hanya menyentuh cabang pratinjau tampilan agar struktur sabit redup tampak oleh mata pengamat tanpa mengubah nilai piksel pada linear_result.",
    outputs: "display_result [0.0, 1.0] & pratinjau QImage",
  },
  {
    stepNumber: "09",
    code: "SCIENTIFIC EXPORT",
    title: "Ekspor Terpisah & Audit Riwayat",
    modeTag: "Wajib",
    summary: "Menyimpan master linear, visual display, snapshot layar, log console, dan riwayat parameter.",
    technicalDetail:
      "Keluaran linear (FITS/TIFF float32 + header riwayat) dipisahkan dari keluaran visual (PNG 8-bit & Quick Snapshot) dengan penamaan unik anti-overwrite sumber.",
    outputs: "Berkas *_linear (.fits/.tif), *_display (.png), laporan JSON & log",
  },
];

export const INTEGRITY_LAYERS: readonly IntegrityLayer[] = [
  {
    code: "A",
    title: "Original Source Data",
    dtype: "float32 (read-only)",
    role: "Salinan awal nilai piksel dari berkas sumber asli.",
    guarantee: "File di disk tidak pernah ditimpa atau dimodifikasi (verifikasi SHA-256 sumber tetap identik).",
  },
  {
    code: "B",
    title: "Calibrated Data",
    dtype: "float32 (opsional)",
    role: "Citra setelah dibagi Master Flat ternormalisasi jika kalibrasi flat diaktifkan.",
    guarantee: "Tetap linear tanpa dark/bias tersembunyi dan selalu mencatat kompatibilitas Master Flat.",
  },
  {
    code: "C / D",
    title: "Scientific Linear Result",
    dtype: "float32 linear",
    role: "Hasil Stacking (multi-frame) dan Background Extraction sebelum CLAHE maupun stretch.",
    guarantee: "Diekspor terpisah ke FITS/TIFF ilmiah lengkap dengan riwayat proses pada header FITS.",
  },
  {
    code: "E",
    title: "Derived Enhanced Data",
    dtype: "float32 nonlinear",
    role: "Salinan terpisah setelah Engine 2 (CLAHE luminance-aware).",
    guarantee: "Tidak pernah menimpa cabang linear_result dan tidak memakai sharpening atau smoothing otomatis.",
  },
  {
    code: "F",
    title: "Display Preview",
    dtype: "float32 [0.0, 1.0] → 8-bit preview",
    role: "Cabang akhir setelah Histogram Transformation (MTF / Asinh / GHS) untuk tampilan layar & ekspor PNG.",
    guarantee: "Meningkatkan keterlihatan visual tanpa mencampurkan kurva stretch ke data linear master.",
  },
];

export const NON_INVENTION_RULES = [
  "Tidak menggunakan rekonstruksi citra generatif atau model AI untuk menambal maupun menggambar hilal.",
  "Tidak melakukan image registration, rotasi, atau warping geometris otomatis saat stacking (ambang cek pergeseran bersifat baca-saja).",
  "Tidak menjalankan KOMBAT, noise reduction, smoothing, maupun sharpening otomatis pada pipeline MVP 1.0.",
  "Seluruh parameter profil, metode, peringatan overcorrection, serta frame yang dikecualikan dicatat secara transparan.",
] as const;

export const ROADMAP_STAGES: readonly RoadmapStage[] = [
  {
    id: "mvp-1",
    stage: "v1.0 – v1.1.3",
    title: "Automated Astronomical Image Processing",
    statusLabel: "Selesai",
    statusKind: "active",
    summary:
      "Fondasi pembacaan multi-format ilmiah, validasi kompatibilitas, kalibrasi flat opsional, stacking tanpa alignment, ekstraksi latar, enhancement/stretch terpisah, laporan Schema v2.0, dan desktop auto-updater.",
    items: [
      { label: "Reader FITS, TIFF, Video (MP4/MOV/AVI), SER, PNG/JPEG & Pipeline BASIC", badge: "Teruji" },
      { label: "RAW Kamera Reader (LibRaw / rawpy)", badge: "Parsial (uji sintetis)" },
      { label: "PyInstaller ONE-DIR & Desktop Auto-Updater (SHA-256)", badge: "Teruji" },
    ],
  },
  {
    id: "v1-2-0",
    stage: "v1.2.0 (Saat Ini)",
    title: "Quantitative Hilal Analysis, AHD ALPHA & Unified Storage",
    statusLabel: `Aktif · Rilis v${siteConfig.version}`,
    statusKind: "active",
    summary:
      "Integrasi penuh workspace Quantitative Hilal Analysis (Phase 1–3), deteksi kandidat AHD ALPHA berbasis YOLO11n, penyimpanan terpusat berbasis folder sumber, dan optimasi startup cepat.",
    items: [
      { label: "Quantitative Phase 1–3 (Photometry, Morphometry, Geometry)", badge: "Teruji Sintetis" },
      { label: "Automatic Hilal Detection (AHD — YOLO11n Exp 3, CPU-ready)", badge: "ALPHA" },
      { label: "Source-Based Unified Output Directory & Automatic Session Log", badge: "Teruji" },
      { label: `Installer Windows (${siteConfig.installerFilename})`, badge: `Tersedia (v${siteConfig.version})` },
    ],
  },
  {
    id: "next-planned",
    stage: "Berikutnya",
    title: "Field Validation & Export Expansion",
    statusLabel: "Planned (Direncanakan)",
    statusKind: "planned",
    summary:
      "Validasi lapangan lintas dataset observasi hilal nyata, perluasan ekspor langsung, dan dukungan kalibrasi lanjutan.",
    items: [
      { label: "Validasi ilmiah lapangan AHD & Quantitative Phase 1–3 pada dataset observasi nyata", badge: "Planned" },
      { label: "Ekspor langsung file kurva (Curves) & CSV/JSON di Metadata Inspector", badge: "Planned" },
      { label: "Kalibrasi Dark/Bias opsional & uji kamera RAW lapangan beragam model", badge: "Planned" },
    ],
  },
];

export const TECH_SPECS: readonly TechSpecRow[] = [
  {
    category: "Platform & OS",
    parameter: "Windows Desktop (64-bit)",
    detail: "Teruji pada Windows 10 dan Windows 11 (64-bit) dengan installer per-user Inno Setup 7.",
    verificationTag: "Win10 & Win11 Teruji",
  },
  {
    category: "Arsitektur Runtime",
    parameter: "Python 3.10.11 (64-bit) + PySide6 6.12.0",
    detail: "Arsitektur modular (core, storage, input_manager, processing, ahd, quantitative, output_manager, gui) dengan worker thread dan PyInstaller ONE-DIR.",
    verificationTag: "Terverifikasi",
  },
  {
    category: "Pustaka Ilmiah & AI",
    parameter: "NumPy · SciPy · scikit-image · Astropy · PyTorch CPU · Ultralytics",
    detail: "NumPy 2.2.6, SciPy 1.15.3, scikit-image 0.25.2, Astropy 6.1.7, OpenCV, tifffile, rawpy, PyAV (FFmpeg), PyTorch 2.14.1+cpu, Ultralytics 8.4.222.",
    verificationTag: "Terkunci di Build",
  },
  {
    category: "Kebutuhan Hardware",
    parameter: "CPU 64-bit (Tanpa Wajib GPU NVIDIA)",
    detail: "Seluruh pemrosesan citra, Quantitative Phase 1–3, dan AHD YOLO11n berjalan penuh di CPU tanpa memerlukan kartu grafis NVIDIA.",
    verificationTag: "CPU-Ready",
  },
  {
    category: "Format Input Didukung",
    parameter: "Citra Tunggal, Sequence, Video & SER",
    detail: "FITS (.fit, .fits, .fts), TIFF (.tif, .tiff), RAW (.cr2, .cr3, .nef, .arw, .dng, .orf, .raf, .rw2, .pef, .srw), PNG, JPEG, BMP, Video (.mp4, .mov, .avi), dan SER (.ser).",
    verificationTag: "RAW Parsial · Lainnya Teruji",
  },
  {
    category: "Format Output",
    parameter: "Linear Master, Visual, & Laporan Kuantitatif",
    detail: "Linear ilmiah: FITS & TIFF float32. Visual: PNG & SVG (geometri Phase 3). Data/log: CSV, JSON (Schema v2.0), JSONL, LOG, TXT.",
    verificationTag: "Teruji",
  },
  {
    category: "Penanganan Berkas",
    parameter: "Source-Based Output Storage & Read-Only Source",
    detail: "Berkas sumber tidak pernah dimodifikasi; seluruh hasil ekspor dan session log otomatis diarahkan ke folder tempat berkas sumber dibuka (dengan anti-collision & penulisan atomik).",
    verificationTag: "Teruji",
  },
];

export const FAQ_ITEMS: readonly FaqItem[] = [
  {
    id: "what-is-hilalone",
    question: "Apa itu HILALONE?",
    answer:
      "HILALONE (Automated Hilal Image Processing) adalah perangkat lunak desktop Windows untuk membaca, mengolah (workflow BASIC), mendeteksi kandidat (AHD ALPHA), dan menganalisis citra hilal secara kuantitatif (Phase 1–3) dengan prinsip ilmiah yang transparan.",
  },
  {
    id: "supported-formats",
    question: "Format gambar dan video apa saja yang didukung?",
    answer:
      "Mendukung citra tunggal maupun sequence berupa FITS (.fit/.fits/.fts termasuk Multi-HDU), TIFF (.tif/.tiff termasuk Multi-Page), PNG, JPEG, BMP, kamera RAW (.cr2, .cr3, .nef, .arw, .dng, dan lainnya via LibRaw), video MP4/MOV/AVI, serta video astronomi SER (.ser).",
  },
  {
    id: "gpu-requirement",
    question: "Apakah HILALONE memerlukan GPU NVIDIA?",
    answer:
      "Tidak. Seluruh alur pemrosesan citra, Quantitative Hilal Analysis Phase 1–3, maupun deteksi kandidat AHD (YOLO11n) berjalan langsung di CPU (PyTorch CPU-only) pada Windows 10/11 64-bit.",
  },
  {
    id: "how-ahd-works",
    question: "Bagaimana cara kerja Automatic Hilal Detection (AHD)?",
    answer:
      "AHD (status ALPHA) memuat model YOLO11n secara lazy hanya saat diaktifkan, mendukung Standard Scan (1 pass) dan Deep Scan (Multi-View TTA) dengan preset confidence threshold. Skor confidence adalah prediksi model AI, bukan penentu visibilitas astronomis—verifikasi manusia tetap wajib.",
  },
  {
    id: "what-is-quantitative",
    question: "Apa itu Quantitative Hilal Analysis (Phase 1–3)?",
    answer:
      "Workspace pengukuran ilmiah terpisah yang menyediakan Phase 1 Photometry (SNR, CNR, kontras lokal), Phase 2 Morphometry (segmentasi, centerline, luas, profil ketebalan), dan Phase 3 Geometry (circle/ellipse fitting, arc angle, radius kelengkungan, chord, sagitta) beserta ekspor CSV/JSON/PNG/SVG.",
  },
  {
    id: "where-outputs-saved",
    question: "Di mana hasil penyimpanan dan log disimpan?",
    answer:
      "Melalui Source-Based Unified Output Directory System, seluruh dialog Save/Export (Snapshot, Histogram, Hasil Pemrosesan, Quantitative Phase 1–3, Console Log) dan session log otomatis diarahkan langsung ke folder tempat berkas citra atau video sumber Anda dibuka.",
  },
  {
    id: "how-check-updates",
    question: "Bagaimana cara memeriksa pembaruan aplikasi?",
    answer:
      "Anda dapat membuka menu Help → Check for Updates atau menekan tombol Check for Updates di dialog About HILALONE. Aplikasi juga memeriksa rilis stabil terbaru GitHub Releases secara asinkron di latar belakang dengan verifikasi checksum SHA-256.",
  },
];
