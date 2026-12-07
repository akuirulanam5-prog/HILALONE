import { useRef } from "react";
import { Compass, Download, FileCheck2, Layers, ShieldCheck, Telescope } from "lucide-react";
import { HeroVisualShowcase } from "../components/HeroVisualShowcase";
import { HERO_HIGHLIGHTS, HERO_PILLARS } from "../data/hilaloneData";
import { siteConfig } from "../data/siteConfig";
import { usePointerParallax } from "../hooks/usePointerParallax";

const PILLAR_ICONS = {
  readonly: ShieldCheck,
  "no-align": Layers,
  "split-output": FileCheck2,
} as const;

export function HeroSection() {
  const heroFrameRef = useRef<HTMLDivElement | null>(null);
  const observatoryLayerRef = useRef<HTMLDivElement | null>(null);
  usePointerParallax(heroFrameRef, observatoryLayerRef, 6);

  return (
    <section id="beranda" className="hero">
      <div className="container">
        <div ref={heroFrameRef} className="hero-frame">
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
            </div>

            {/* Dedicated Observatory Stage: THE CRESCENT IN MOTION (unobstructed + subtle desktop parallax) */}
            <div className="hero__observatory-stage hero-enter hero-enter--d4" aria-hidden="true">
              <div ref={observatoryLayerRef} className="hero__observatory-parallax">
              <svg className="hero-observatory-svg" viewBox="0 0 460 380" fill="none">
                <defs>
                  <radialGradient id="obsCrescentAura" cx="50%" cy="50%" r="50%">
                    <stop offset="0%" stopColor="rgba(56, 189, 248, 0.16)" />
                    <stop offset="68%" stopColor="rgba(56, 189, 248, 0.04)" />
                    <stop offset="100%" stopColor="rgba(56, 189, 248, 0)" />
                  </radialGradient>
                </defs>

                {/* Subtle atmospheric halo behind the crescent */}
                <circle className="obs-aura" cx="230" cy="190" r="148" fill="url(#obsCrescentAura)" />

                {/* Coordinate reference lines & degree reticle ticks */}
                <line className="obs-grid-line" x1="230" y1="18" x2="230" y2="362" />
                <line className="obs-grid-line" x1="34" y1="190" x2="426" y2="190" />
                <line className="obs-grid-line obs-grid-line--diag" x1="98" y1="58" x2="362" y2="322" />
                <line className="obs-grid-line obs-grid-line--diag" x1="362" y1="58" x2="98" y2="322" />

                {/* Reticle tick marks */}
                <line className="obs-tick" x1="224" y1="28" x2="236" y2="28" />
                <line className="obs-tick" x1="224" y1="352" x2="236" y2="352" />
                <line className="obs-tick" x1="68" y1="184" x2="68" y2="196" />
                <line className="obs-tick" x1="392" y1="184" x2="392" y2="196" />

                {/* Two concentric orbital paths */}
                <circle className="obs-orbit-arc" cx="230" cy="190" r="116" />
                <circle className="obs-orbit-arc obs-orbit-arc--outer" cx="230" cy="190" r="160" />

                {/* Crescent outline drawn smoothly once on entrance -> subtle fill fade-in */}
                <path
                  className="obs-crescent-stroke"
                  pathLength={100}
                  d="M278 106 A90 90 0 1 0 278 274 A70 70 0 1 1 278 106 Z"
                />

                {/* Slow orbital guide markers */}
                <g className="obs-orbit-rotator">
                  <circle cx="346" cy="190" r="3.4" fill="#38bdf8" opacity="0.9" />
                  <circle cx="346" cy="190" r="8" stroke="rgba(56,189,248,0.36)" strokeWidth="1" />
                </g>
                <g className="obs-orbit-rotator--reverse">
                  <circle cx="230" cy="30" r="2.5" fill="#93c5fd" opacity="0.72" />
                  <circle cx="230" cy="30" r="6" stroke="rgba(147,197,253,0.28)" strokeWidth="1" />
                </g>

                {/* Subtle star field markers */}
                <circle className="obs-star-dot" cx="84" cy="74" r="1.5" />
                <circle className="obs-star-dot obs-star-dot--b" cx="388" cy="96" r="1.7" />
                <circle className="obs-star-dot obs-star-dot--c" cx="372" cy="318" r="1.4" />
                <circle className="obs-star-dot obs-star-dot--b" cx="72" cy="298" r="1.3" />
                <circle className="obs-star-dot obs-star-dot--c" cx="144" cy="46" r="1.2" />
                <circle className="obs-star-dot" cx="332" cy="346" r="1.2" />
              </svg>
              </div>

              <div className="hero__observatory-telemetry">
                <span>LINEAR FLOAT32 · DETERMINISTIC</span>
                <span>PHASE 1–3 · AHD ALPHA</span>
              </div>
            </div>
          </div>

          <dl
            className="hero__highlights hero-enter hero-enter--d5"
            aria-label={`Ringkasan teknis versi ${siteConfig.version}`}
          >
            {HERO_HIGHLIGHTS.map((item) => (
              <div key={item.label} className="highlight-stat">
                <dt className="highlight-stat__label">{item.label}</dt>
                <dd className="highlight-stat__value">{item.value}</dd>
              </div>
            ))}
          </dl>

          <div className="hero__showcase-stage hero-enter hero-enter--d6">
            <HeroVisualShowcase />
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
