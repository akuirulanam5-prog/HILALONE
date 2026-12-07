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
          <svg
            className="hero-crescent-arc"
            viewBox="0 0 260 260"
            fill="none"
            aria-hidden="true"
          >
            <path
              className="hero-crescent-arc__path"
              d="M210 42 A112 112 0 1 0 210 218 A88 88 0 1 1 210 42 Z"
              stroke="currentColor"
              strokeWidth="1.25"
            />
          </svg>
          <div className="hero__grid">
            <div className="hero__copy">
              <div className="hero__meta">
                <Telescope size={15} aria-hidden="true" />
                <span>
                  {siteConfig.appName} v{siteConfig.version} · {siteConfig.platform}
                </span>
              </div>

              <h1 id="konten-judul" className="hero__title" tabIndex={-1}>
                See the Crescent.{" "}
                <span className="hero__title-accent">Measure the Evidence.</span>
              </h1>

              <p className="hero__desc">
                HILALONE mengintegrasikan pengolahan citra, deteksi kandidat hilal, dan analisis
                kuantitatif dalam satu perangkat lunak desktop Windows yang deterministik.
              </p>

              <blockquote className="hero__philosophy">
                &ldquo;{siteConfig.philosophy}&rdquo;
              </blockquote>

              <div className="hero__actions">
                <a href="#unduh" className="btn btn--primary">
                  <Download size={18} aria-hidden="true" />
                  <span>Download for Windows (v{siteConfig.version})</span>
                </a>
                <a href="#kuantitatif" className="btn btn--navy-outline">
                  <Compass size={18} aria-hidden="true" />
                  <span>Explore Quantitative Analysis</span>
                </a>
              </div>

              <dl className="hero__highlights" aria-label={`Ringkasan teknis versi ${siteConfig.version}`}>
                {HERO_HIGHLIGHTS.map((item) => (
                  <div key={item.label} className="highlight-stat">
                    <dt className="highlight-stat__label">{item.label}</dt>
                    <dd className="highlight-stat__value">{item.value}</dd>
                  </div>
                ))}
              </dl>
            </div>

            <div className="hero__visual-col">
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
