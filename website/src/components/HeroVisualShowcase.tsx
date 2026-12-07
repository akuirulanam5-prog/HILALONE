import { useState } from "react";
import { Moon, SunMedium } from "lucide-react";

export function HeroVisualShowcase() {
  const [nightMode, setNightMode] = useState(false);

  const shotSrc = nightMode
    ? "/images/product/02-image-processing-night.webp"
    : "/images/product/02-image-processing.webp";
  const iconWebp = "/branding/hilalone-icon-standard-96.webp";

  return (
    <figure className={`hero-visual${nightMode ? " hero-visual--night" : ""}`}>
      <div className="hero-visual__topbar">
        <div className="hero-visual__identity">
          <img
            className="hero-visual__mini-icon"
            src={iconWebp}
            alt=""
            width={22}
            height={22}
          />
          <span className="hero-visual__mode-label">
            {nightMode ? "NIGHT VISION RED" : "STANDARD DARK"}
          </span>
          <span className="hero-visual__status-pill">HILALONE v1.2.0 · Demo</span>
        </div>

        <div className="theme-toggle-group" role="group" aria-label="Pratinjau tema antarmuka desktop">
          <button
            type="button"
            className={`theme-toggle-btn${!nightMode ? " is-active" : ""}`}
            aria-pressed={!nightMode}
            onClick={() => setNightMode(false)}
          >
            <SunMedium size={14} aria-hidden="true" />
            <span>Dark</span>
          </button>
          <button
            type="button"
            className={`theme-toggle-btn${nightMode ? " is-active" : ""}`}
            aria-pressed={nightMode}
            onClick={() => setNightMode(true)}
          >
            <Moon size={14} aria-hidden="true" />
            <span>Night Red</span>
          </button>
        </div>
      </div>

      <div className="hero-visual__screen">
        <img
          src={shotSrc}
          alt={
            nightMode
              ? "Tangkapan layar aktual HILALONE v1.2.0 dalam tema Night Vision Red memakai data demonstrasi sabit sintetis"
              : "Tangkapan layar aktual HILALONE v1.2.0 dalam tema Standard Dark memakai data demonstrasi sabit sintetis"
          }
          width={1280}
          height={740}
          fetchPriority="high"
        />
      </div>

      <figcaption className="hero-visual__caption">
        <span>Tangkapan Layar Aktual HILALONE v1.2.0 (PySide6)</span>
        <span>Menggunakan data demonstrasi sabit sintetis</span>
      </figcaption>
    </figure>
  );
}
