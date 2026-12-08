import { useState } from "react";
import { ChevronLeft, ChevronRight, Expand, Monitor } from "lucide-react";
import { ScreenshotLightbox } from "../components/ScreenshotLightbox";
import { SectionHeader } from "../components/SectionHeader";
import { SCREENSHOTS } from "../data/hilaloneData";
import { siteConfig } from "../data/siteConfig";

export function PreviewGallerySection() {
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [pushDir, setPushDir] = useState<"none" | "next" | "prev">("none");
  const [lightboxIdx, setLightboxIdx] = useState<number | null>(null);

  const selectShot = (nextIdx: number, dir?: "next" | "prev") => {
    const wrapped = (nextIdx + SCREENSHOTS.length) % SCREENSHOTS.length;
    setPushDir(dir ?? (wrapped >= selectedIdx ? "next" : "prev"));
    setSelectedIdx(wrapped);
  };

  const active = SCREENSHOTS[selectedIdx];
  const peek = SCREENSHOTS[(selectedIdx + 1) % SCREENSHOTS.length];
  const pushClass =
    pushDir === "next" ? " push-in--next" : pushDir === "prev" ? " push-in--prev" : "";

  return (
    <section id="antarmuka" className="section section--light">
      <div className="container">
        <div className="section-panel">
          <SectionHeader
            eyebrow="Pratinjau Antarmuka Nyata"
            title={`Showcase Desktop HILALONE v${siteConfig.version}`}
            subtitle="Seluruh tangkapan layar diambil langsung dari aplikasi PySide6 HILALONE. Citra pemrosesan menggunakan data uji sintetis, bukan hasil observasi nyata."
            centered
            icon={<Monitor size={14} aria-hidden="true" />}
          />

          <div className="gallery-spotlight">
            <div className="gallery-deck">
              <div className="gallery-deck__back" aria-hidden="true">
                <img
                  src={peek.src800}
                  alt=""
                  width={800}
                  height={450}
                  loading="lazy"
                />
              </div>

              <button
                type="button"
                className="gallery-deck__front"
                onClick={() => setLightboxIdx(selectedIdx)}
                aria-label={`Perbesar screenshot: ${active.title}`}
              >
                <img
                  key={active.id}
                  className={`gallery-stage__img${pushClass}`}
                  src={active.src1600}
                  srcSet={`${active.src800} 800w, ${active.src1600} 1600w`}
                  sizes="(max-width: 900px) 100vw, 680px"
                  alt={active.alt}
                  width={1600}
                  height={900}
                  loading="lazy"
                />
                <span className="gallery-stage__zoom-bar" aria-hidden="true">
                  <Expand size={15} />
                  <span>Perbesar Tampilan</span>
                </span>
              </button>
            </div>

            <div className="gallery-spotlight__side">
              <div className="card gallery-detail-card">
                <div className="gallery-detail-card__top">
                  <span className="eyebrow">
                    {active.category}
                    {active.isSyntheticSample ? " · Data Uji Sintetis" : ""}
                  </span>
                  <span className="pager-status">
                    {String(selectedIdx + 1).padStart(2, "0")} /{" "}
                    {String(SCREENSHOTS.length).padStart(2, "0")}
                  </span>
                </div>

                <h3 className="gallery-detail-card__title">{active.title}</h3>
                <p className="card__text">{active.caption}</p>

                <div className="gallery-detail-card__pager">
                  <button
                    type="button"
                    className="btn btn--secondary btn--sm"
                    onClick={() => selectShot(selectedIdx - 1, "prev")}
                    aria-label="Screenshot sebelumnya"
                  >
                    <ChevronLeft size={16} aria-hidden="true" />
                    <span>Sebelumnya</span>
                  </button>
                  <button
                    type="button"
                    className="btn btn--secondary btn--sm"
                    onClick={() => selectShot(selectedIdx + 1, "next")}
                    aria-label="Screenshot berikutnya"
                  >
                    <span>Berikutnya</span>
                    <ChevronRight size={16} aria-hidden="true" />
                  </button>
                </div>
              </div>

              <button
                type="button"
                className="btn btn--dark-cta gallery-spotlight__cta"
                onClick={() => setLightboxIdx(selectedIdx)}
              >
                <Expand size={17} aria-hidden="true" />
                <span>Buka Pratinjau Modal Penuh</span>
              </button>
            </div>
          </div>

          <div className="thumb-grid" role="list" aria-label="Daftar screenshot antarmuka">
            {SCREENSHOTS.map((shot, idx) => {
              const isActive = idx === selectedIdx;
              return (
                <button
                  key={shot.id}
                  type="button"
                  className={`thumb-btn${isActive ? " is-active" : ""}`}
                  aria-pressed={isActive}
                  onClick={() => selectShot(idx)}
                >
                  <img
                    src={shot.src800}
                    alt={shot.title}
                    width={800}
                    height={450}
                    loading="lazy"
                  />
                  <span className="thumb-btn__label">{shot.title}</span>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      <ScreenshotLightbox
        items={SCREENSHOTS}
        activeIndex={lightboxIdx}
        onClose={() => setLightboxIdx(null)}
        onChangeIndex={(next) => {
          setLightboxIdx(next);
          setSelectedIdx(next);
        }}
      />
    </section>
  );
}
