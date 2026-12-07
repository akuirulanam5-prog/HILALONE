import { useState } from "react";
import { Activity, Compass, Ruler } from "lucide-react";
import { ScientificVizMini } from "../components/ScientificVizMini";
import { SectionHeader } from "../components/SectionHeader";

interface QuantPhaseSpec {
  readonly id: "phase1" | "phase2" | "phase3";
  readonly badge: string;
  readonly title: string;
  readonly subtitle: string;
  readonly metrics: readonly string[];
  readonly exports: string;
  readonly image: string;
  readonly alt: string;
}

const QUANT_PHASES: readonly QuantPhaseSpec[] = [
  {
    id: "phase1",
    badge: "PHASE 1 · PHOTOMETRY",
    title: "Photometric Analysis",
    subtitle:
      "Mengukur distribusi intensitas sinyal sabit terhadap latar langit lokal pada data linear tanpa distorsi stretch.",
    metrics: [
      "Signal & background statistics (mean, median, robust sigma)",
      "Local SNR (Signal-to-Noise Ratio) estimate",
      "CNR (Contrast-to-Noise Ratio) & kontras lokal",
      "Inspeksi ROI sinyal & beberapa ROI latar langit",
    ],
    exports: "Ekspor CSV, JSON, ROI JSON, & Histogram CSV langsung ke folder sumber.",
    image: "/images/product/real-quant-phase1-photometry.webp",
    alt: "Hasil nyata Phase 1 Photometry HILALONE v1.2.0 pada moon.avi (SNR Lokal 5.58 sigma, CNR 3.32, Kontras Rel 0.939)",
  },
  {
    id: "phase2",
    badge: "PHASE 2 · MORPHOMETRY",
    title: "Dimensional & Morphological Measurement",
    subtitle:
      "Mengekstraksi struktur sabit terukur melalui segmentasi terkontrol, centerline, dan profil ketebalan.",
    metrics: [
      "Segmentasi wilayah sabit dengan kontrol threshold & refinement",
      "Luas area sabit (crescent area) & komponen terhubung",
      "Ekstraksi centerline & panjang busur (arc length)",
      "Profil ketebalan sabit (thickness profile) sepanjang busur",
    ],
    exports: "Ekspor Mask PNG, Morphometry Overlay PNG, Morphometry CSV/JSON, & Thickness Profile CSV.",
    image: "/images/product/real-quant-phase2-morphometry.webp",
    alt: "Hasil nyata Phase 2 Morphometry HILALONE v1.2.0 pada moon.avi (Mask Area 13117 px2, Max Feret 912.3 px, centerline, dan profil ketebalan)",
  },
  {
    id: "phase3",
    badge: "PHASE 3 · GEOMETRY",
    title: "Geometrical & Curvature Analysis",
    subtitle:
      "Memodelkan geometri busur sabit secara numerik menggunakan circle fitting, ellipse fitting, dan analisis kelengkungan.",
    metrics: [
      "Circle fitting & ellipse fitting pada titik centerline",
      "Arc angle & radius of curvature terukur",
      "Pengukuran chord & sagitta sabit",
      "Analisis residual sudut & profil kelengkungan lokal",
    ],
    exports: "Ekspor Geometry SVG, Geometry Overlay PNG, Curvature CSV, Residuals CSV, & Geometry JSON.",
    image: "/images/product/real-quant-phase3-geometry.webp",
    alt: "Hasil nyata Phase 3 Geometry HILALONE v1.2.0 pada moon.avi (Sudut Pusat 90.83 derajat, Circle Fit EXCELLENT, Radius 630.1 px, chord, sagitta, dan grafik kelengkungan)",
  },
];

const PHASE_ICONS = {
  phase1: Activity,
  phase2: Ruler,
  phase3: Compass,
} as const;

export function QuantitativeSection() {
  const [activeId, setActiveId] = useState<QuantPhaseSpec["id"]>("phase1");
  const active = QUANT_PHASES.find((p) => p.id === activeId) ?? QUANT_PHASES[0];

  return (
    <section id="kuantitatif" className="section section--alt">
      <div className="container">
        <SectionHeader
          eyebrow="QUANTITATIVE HILAL ANALYSIS · v1.2.0"
          title="Pengukuran Ilmiah Phase 1 hingga Phase 3"
          subtitle="Workspace analisis kuantitatif terintegrasi dengan sinkronisasi layer citra dan ROI aktif untuk mengevaluasi fotometri, morfologi, dan geometri sabit secara terstruktur."
        />

        <div className="quant-flow-connector" aria-hidden="true">
          <span>01 PHOTOMETRY</span>
          <span className="quant-flow-line" />
          <span>02 MORPHOMETRY</span>
          <span className="quant-flow-line" />
          <span>03 GEOMETRY</span>
        </div>

        <div className="quant-tabs" role="tablist" aria-label="Fase Analisis Kuantitatif">
          {QUANT_PHASES.map((phase) => {
            const IconComp = PHASE_ICONS[phase.id];
            const isSelected = phase.id === activeId;
            return (
              <button
                key={phase.id}
                type="button"
                role="tab"
                aria-selected={isSelected}
                className={`quant-tab${isSelected ? " is-active" : ""}`}
                onClick={() => setActiveId(phase.id)}
              >
                <IconComp size={16} aria-hidden="true" />
                <span>{phase.badge}</span>
              </button>
            );
          })}
        </div>

        <div key={active.id} className="quant-showcase quant-showcase--animated" role="tabpanel">
          <div className="quant-showcase__info">
            <span className="quant-showcase__eyebrow">{active.badge}</span>
            <h3 className="quant-showcase__title">{active.title}</h3>
            <p className="quant-showcase__desc">{active.subtitle}</p>
            <ul className="quant-showcase__list">
              {active.metrics.map((m) => (
                <li key={m}>{m}</li>
              ))}
            </ul>
            <ScientificVizMini phase={active.id} />
            <p className="quant-showcase__exports">
              <strong>Format Ekspor:</strong> {active.exports}
            </p>
            <p className="quant-showcase__note">
              Catatan ilmiah: akurasi pengukuran bergantung pada kualitas citra dan ketepatan
              segmentasi ROI; interpretasi hasil mengikuti batasan data pengamatan.
            </p>
          </div>

          <figure className="quant-showcase__media">
            <img
              src={active.image}
              alt={active.alt}
              width={1280}
              height={740}
              loading="lazy"
            />
            <figcaption>
              Tangkapan layar aktual HILALONE v1.2.0 — {active.title}
            </figcaption>
          </figure>
        </div>
      </div>
    </section>
  );
}
