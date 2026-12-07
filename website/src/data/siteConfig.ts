export interface SiteConfig {
  readonly appName: string;
  readonly fullTitle: string;
  readonly tagline: string;
  readonly philosophy: string;
  readonly version: string;
  readonly mvpStage: string;
  readonly platform: string;
  readonly downloadAvailable: boolean;
  readonly downloadUrl: string | null;
  readonly installerFilename: string;
  readonly fileSize: string | null;
  readonly supportedWindows: string;
  readonly releaseDate: string | null;
  readonly sha256: string | null;
  readonly releasePageUrl: string | null;
  readonly manualUrl: string | null;
  readonly manualFilename: string;
  readonly manualFileSize: string | null;
  readonly releaseHighlights: readonly string[];
  readonly githubUrl: string;
  readonly repoIsPublic: boolean;
  readonly canonicalUrl: string | null;
  readonly copyrightHolder: string;
  readonly copyrightYear: string;
}

export const siteConfig: SiteConfig = {
  appName: "HILALONE",
  fullTitle: "HILALONE — Automated Hilal Image Processing",
  tagline: "Scientific Astronomical Image Processing & Quantitative Hilal Analysis",
  philosophy: "Enhance the Signal, Never Invent the Signal.",
  version: "1.2.0",
  mvpStage: "Stable Release",
  platform: "Windows Desktop (64-bit)",

  // Konfigurasi terpusat distribusi installer Windows v1.2.0 (SHA-256 terhitung dari build aktual).
  downloadAvailable: true,
  downloadUrl:
    "https://github.com/akuirulanam5-prog/HILALONE/releases/download/v1.2.0/HILALONE_Setup_v1.2.0.exe",
  installerFilename: "HILALONE_Setup_v1.2.0.exe",
  fileSize: "262,4 MB (275.163.669 byte)",
  supportedWindows: "Windows 10 dan 11 (64-bit, installer per-user)",
  releaseDate: "7 Desember 2026",
  sha256: "5f006e35b625c714ac1f23edda822ef9378e41b781ef715c5f28663f6cea501a",
  releasePageUrl: "https://github.com/akuirulanam5-prog/HILALONE/releases/tag/v1.2.0",
  manualUrl: "/docs/HILALONE_User_Manual_v1.1.3.pdf",
  manualFilename: "HILALONE_User_Manual_v1.1.3.pdf",
  manualFileSize: "3,67 MB (38 halaman)",
  releaseHighlights: [
    "Quantitative Hilal Analysis (Phase 1–3): Fotometri & SNR, Segmentasi & Morfometri sabit, serta Circle/Ellipse Fitting & profil kelengkungan.",
    "Automatic Hilal Detection (AHD — ALPHA): Deteksi kandidat berbasis YOLO11n (Standard Scan & Deep Scan TTA, lazy-loaded, CPU-ready).",
    "Source-Based Unified Output Directory: Seluruh hasil ekspor (FITS/TIFF/PNG/CSV/JSON/SVG) dan session log otomatis diarahkan ke folder sumber aktif.",
    "Penyederhanaan workflow utama ke BASIC, optimasi startup cepat (~2,4 detik), sinkronisasi title bar Windows DWM, dan Check for Updates langsung dari About HILALONE.",
  ],

  githubUrl: "https://github.com/akuirulanam5-prog/HILALONE",
  repoIsPublic: true,
  canonicalUrl: "https://hilalone-website.vercel.app",

  copyrightHolder: "HILALONE Project",
  copyrightYear: "2026",
};
