import { Layers } from "lucide-react";
import {
  ProductScreenshotCarousel,
  type CarouselSlide,
} from "../components/ProductScreenshotCarousel";
import { SectionHeader } from "../components/SectionHeader";

const EXPLORE_SLIDES: readonly CarouselSlide[] = [
  {
    id: "explore-main-app",
    tag: "01 · MAIN APPLICATION",
    title: "Main Application — Workspace Observasi Terpadu",
    description:
      "Antarmuka desktop Windows berbasis PySide6 dengan kontrol pemrosesan terstruktur, viewer presisi, dan penyimpanan otomatis ke folder sumber aktif.",
    src: "/images/product/real-01-welcome-dark.webp",
    alt: "Tangkapan layar aktual antarmuka utama HILALONE v1.2.0 dalam tema Standard Dark",
  },
  {
    id: "explore-automated-processing",
    tag: "02 · AUTOMATED PROCESSING",
    title: "Automated Image Processing (Workflow BASIC)",
    description:
      "Pipeline deterministik 300 frame moon.avi: Flat-Field Calibration opsional, Arithmetic Mean Stacking, Auto RBF background extraction, dan CLAHE terkontrol.",
    src: "/images/product/real-03-processing-result.webp",
    alt: "Tangkapan layar aktual hasil pemrosesan otomatis BASIC HILALONE v1.2.0 pada 300 frame moon.avi",
  },
  {
    id: "explore-ahd",
    tag: "03 · AHD ALPHA",
    title: "Automatic Hilal Detection (YOLO11n Deep Scan)",
    description:
      "Deteksi kandidat hilal lokal berbasis CPU dengan skor kepercayaan 75.5% dan penandaan bounding box sebagai alat bantu verifikasi pengamat.",
    src: "/images/product/real-04-ahd-detection.webp",
    alt: "Tangkapan layar aktual deteksi kandidat AHD HILALONE v1.2.0 pada moon.avi dengan skor 75.5%",
  },
  {
    id: "explore-quant-photometry",
    tag: "04 · QUANTITATIVE PHASE 1",
    title: "Quantitative Photometric Analysis",
    description:
      "Pengukuran SNR lokal (5.58 σ), CNR (3.32), Net Flux, serta perbandingan statistik multi-ROI sinyal dan latar langit pada data linear float32.",
    src: "/images/product/real-quant-phase1-photometry.webp",
    alt: "Tangkapan layar aktual Quantitative Phase 1 Photometry HILALONE v1.2.0 pada moon.avi",
  },
  {
    id: "explore-quant-geometry",
    tag: "05 · QUANTITATIVE PHASE 2 & 3",
    title: "Crescent Morphometry & Geometrical Analysis",
    description:
      "Ekstraksi mask sabit, centerline, profil ketebalan, hingga circle fitting (90.83°, R = 630.1 px, NRMSE = 0.002426) dan grafik kelengkungan lokal.",
    src: "/images/product/real-quant-phase3-geometry.webp",
    alt: "Tangkapan layar aktual Quantitative Phase 3 Geometry dan kelengkungan lokal HILALONE v1.2.0",
  },
];

export function ExploreHilaloneSection() {
  return (
    <section id="jelajahi" className="section section--light">
      <div className="container">
        <div className="section-panel explore-panel">
          <SectionHeader
            eyebrow="EXPLORE HILALONE · v1.2.0"
            title="Jelajahi Alur Kerja Nyata HILALONE"
            subtitle="Lima tampilan inti aplikasi desktop HILALONE v1.2.0 yang berganti otomatis setiap 6 detik. Arahkan kursor, gunakan panah keyboard, atau geser sentuh untuk inspeksi manual."
            icon={<Layers size={14} aria-hidden="true" />}
          />

          <ProductScreenshotCarousel slides={EXPLORE_SLIDES} intervalMs={6000} />
        </div>
      </div>
    </section>
  );
}
