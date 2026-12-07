import { Compass, Download, FileCheck2, Layers, ShieldCheck, Telescope } from "lucide-react";
import { HeroVisualShowcase } from "../components/HeroVisualShowcase";
import { HERO_HIGHLIGHTS, HERO_PILLARS } from "../data/hilaloneData";
import { siteConfig } from "../data/siteConfig";

const PILLAR_ICONS = {
  readonly: ShieldCheck,
  "no-align": Layers,
  "split-output": FileCheck2,
} as const;

export function HeroSection() {
  return (
    <section id="beranda" className="hero">
      <div className="container">
        <div className="hero-frame">
          {/* Signature Astronomical Motion: THE CRESCENT IN MOTION */}
          <div className="hero-observatory-bg" aria-hidden="true">
            <svg className="hero-observatory-svg" viewBox="0 0 520 420" fill="none">
              {/* Coordinate reference lines */}
              <line className="obs-grid-line" x1="260" y1="20" x2="260" y2="400" />
              <line className="obs-grid-line" x1="40" y1="210" x2="480" y2="210" />
              <circle className="obs-orbit-arc" cx="260" cy="210" r="126" />
              <circle className="obs-orbit-arc obs-orbit-arc--outer" cx="260" cy="210" r="174" />

              {/* Crescent outline drawn smoothly once on entrance */}
              <path
                className="obs-crescent-stroke"
                d="M312 126 A92 92 0 1 0 312 294 A72 72 0 1 1 312 126 Z"
              />

              {/* Slow orbital guide markers */}
              <g className="obs-orbit-rotator">
                <circle cx="386" cy="210" r="3.2" fill="#38bdf8" opacity="0.75" />
                <circle cx="386" cy="210" r="7" stroke="rgba(56,189,248,0.28)" strokeWidth="1" />
              </g>
              <g className="obs-orbit-rotator--reverse">
                <circle cx="260" cy="36" r="2.2" fill="#93c5fd" opacity="0.55" />
              </g>

              {/* Subtle static star field markers */}
              <circle className="obs-star-dot" cx="118" cy="78" r="1.4" />
              <circle className="obs-star-dot obs-star-dot--b" cx="442" cy="112" r="1.6" />
              <circle className="obs-star-dot obs-star-dot--c" cx="408" cy="348" r="1.3" />
              <circle className="obs-star-dot obs-star-dot--b" cx="84" cy="316" r="1.2" />
            </svg>
          </div>

          <div className="hero__grid">
            <div className="hero__copy">
              <div className="hero__meta hero-enter hero-enter--d1">
                <Telescope size={15} aria-hidden="true" />
                <span>
                  {siteConfig.appName} v{siteConfig.version} · {siteConfig.platform}
                </span>
              </div>

              <h1 id="konten-judul" className="hero__title hero-enter hero-enter--d2" tabIndex={-1}>
                See the Crescent.{" "}
                <span className="hero__title-accent">Measure the Evidence.</span>
              </h1>

              <p className="hero__desc hero-enter hero-enter--d3">
                HILALONE mengintegrasikan pengolahan citra, deteksi kandidat hilal, dan analisis
                kuantitatif dalam satu perangkat lunak desktop Windows yang deterministik.
              </p>

              <blockquote className="hero__philosophy hero-enter hero-enter--d4">
                &ldquo;{siteConfig.philosophy}&rdquo;
              </blockquote>

              <div className="hero__actions hero-enter hero-enter--d5">
                <a href="#unduh" className="btn btn--primary">
                  <Download size={18} aria-hidden="true" />
                  <span>Download for Windows (v{siteConfig.version})</span>
                </a>
                <a href="#kuantitatif" className="btn btn--navy-outline">
                  <Compass size={18} aria-hidden="true" />
                  <span>Explore Quantitative Analysis</span>
                </a>
              </div>

              <dl
                className="hero__highlights hero-enter hero-enter--d6"
                aria-label={`Ringkasan teknis versi ${siteConfig.version}`}
              >
                {HERO_HIGHLIGHTS.map((item) => (
                  <div key={item.label} className="highlight-stat">
                    <dt className="highlight-stat__label">{item.label}</dt>
                    <dd className="highlight-stat__value">{item.value}</dd>
                  </div>
                ))}
              </dl>
            </div>

            <div className="hero__visual-col hero-enter hero-enter--d5">
              <HeroVisualShowcase />
            </div>
          </div>
        </div>

        <ul className="hero-pillars" aria-label="Pilar utama desain ilmiah">
          {HERO_PILLARS.map((pillar) => {
            const IconComp = PILLAR_ICONS[pillar.id];
            return (
              <li key={pillar.id} className="hero-pillar">
                <div className="hero-pillar__icon-box" aria-hidden="true">
                  <IconComp size={20} />
                </div>
                <div className="hero-pillar__body">
                  <h2 className="hero-pillar__title">{pillar.title}</h2>
                  <p className="hero-pillar__desc">{pillar.summary}</p>
                </div>
              </li>
            );
          })}
        </ul>
      </div>
    </section>
  );
}
