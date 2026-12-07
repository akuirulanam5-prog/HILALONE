import { Milestone } from "lucide-react";
import { SectionHeader } from "../components/SectionHeader";
import { ROADMAP_STAGES } from "../data/hilaloneData";

export function RoadmapSection() {
  return (
    <section id="roadmap" className="section section--light">
      <div className="container">
        <SectionHeader
          eyebrow="Peta Jalan Pengembangan"
          title="Roadmap Resmi Tiga Tahap HILALONE"
          subtitle="Perjalanan pengembangan HILALONE dari v1.0 hingga v1.2.0 (Quantitative Phase 1–3 & AHD ALPHA) serta rencana validasi lapangan lanjutan."
          centered
          icon={<Milestone size={14} aria-hidden="true" />}
        />

        <div className="grid-3 grid-3--subgrid roadmap-grid">
          {ROADMAP_STAGES.map((stage, idx) => {
            const isActive = stage.statusKind === "active";
            const stageNum = String(idx + 1).padStart(2, "0");

            return (
              <article
                key={stage.id}
                className={`card roadmap-card${
                  isActive ? " roadmap-card--focal" : " roadmap-card--quiet"
                }`}
              >
                <div className="roadmap-card__top">
                  <div>
                    <div className="eyebrow roadmap-card__stage">{stage.stage}</div>
                    <span
                      className={`status-badge ${
                        isActive ? "status-badge--ok" : "status-badge--planned"
                      }`}
                    >
                      {stage.statusLabel}
                    </span>
                  </div>
                  <span className="roadmap-card__num" aria-hidden="true">
                    {stageNum}
                  </span>
                </div>

                <div className="roadmap-card__body">
                  <h3 className="card__title roadmap-card__title">{stage.title}</h3>
                  <p className="card__text">{stage.summary}</p>
                </div>

                <ul className="roadmap-list">
                  {stage.items.map((item) => (
                    <li key={item.label} className="roadmap-list__item">
                      <span>{item.label}</span>
                      <span className="roadmap-list__badge">{item.badge}</span>
                    </li>
                  ))}
                </ul>
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
}
