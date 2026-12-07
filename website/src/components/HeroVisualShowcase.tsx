import { useState } from "react";
import { Crosshair, Moon, SunMedium } from "lucide-react";

type ShowcaseMode = "basic" | "ahd" | "night";

const SHOWCASE_MODES: Record<
  ShowcaseMode,
  {
    readonly label: string;
    readonly badge: string;
    readonly src: string;
    readonly alt: string;
    readonly caption: string;
    readonly isNight: boolean;
  }
> = {
  basic: {
    label: "STANDARD DARK · BASIC",
    badge: "moon.avi · 300 Frame",
    src: "/images/product/real-03-processing-result.webp",
    alt: "Tangkapan layar aktual HILALONE v1.2.0 menampilkan hasil pemrosesan otomatis BASIC pada 300 frame moon.avi",
    caption: "Hasil pemrosesan otomatis BASIC — 300 frame moon.avi + Flat-Field + Auto RBF + CLAHE",
    isNight: false,
  },
  ahd: {
    label: "AHD ALPHA · DEEP SCAN",
    badge: "Hilal 75.5% (CPU)",
    src: "/images/product/real-04-ahd-detection.webp",
    alt: "Tangkapan layar aktual HILALONE v1.2.0 menampilkan deteksi kandidat AHD Hilal 75.5% pada moon.avi",
    caption: "Deteksi kandidat AHD (YOLO11n Deep Scan) pada moon.avi — skor 75.5%, verifikasi manusia diperlukan",
    isNight: false,
  },
  night: {
    label: "NIGHT VISION RED",
    badge: "DWM Titlebar Sync",
    src: "/images/product/real-10-welcome-night.webp",
    alt: "Tangkapan layar aktual HILALONE v1.2.0 dalam tema Night Vision Red",
    caption: "Tema observasi malam Night Vision Red — tersinkron penuh hingga title bar Windows",
    isNight: true,
  },
};

export function HeroVisualShowcase() {
  const [mode, setMode] = useState<ShowcaseMode>("basic");
  const active = SHOWCASE_MODES[mode];
  const iconWebp = "/branding/hilalone-icon-standard-96.webp";

  return (
    <figure className={`hero-visual${active.isNight ? " hero-visual--night" : ""}`}>
      <div className="hero-visual__topbar">
        <div className="hero-visual__identity">
          <img
            className="hero-visual__mini-icon"
            src={iconWebp}
            alt=""
            width={22}
            height={22}
          />
          <span className="hero-visual__mode-label">{active.label}</span>
          <span className="hero-visual__status-pill">{active.badge}</span>
        </div>

        <div className="theme-toggle-group" role="group" aria-label="Pilih pratinjau antarmuka HILALONE">
          <button
            type="button"
            className={`theme-toggle-btn${mode === "basic" ? " is-active" : ""}`}
            aria-pressed={mode === "basic"}
            onClick={() => setMode("basic")}
          >
            <SunMedium size={14} aria-hidden="true" />
            <span>BASIC</span>
          </button>
          <button
            type="button"
            className={`theme-toggle-btn${mode === "ahd" ? " is-active" : ""}`}
            aria-pressed={mode === "ahd"}
            onClick={() => setMode("ahd")}
          >
            <Crosshair size={14} aria-hidden="true" />
            <span>AHD</span>
          </button>
          <button
            type="button"
            className={`theme-toggle-btn${mode === "night" ? " is-active" : ""}`}
            aria-pressed={mode === "night"}
            onClick={() => setMode("night")}
          >
            <Moon size={14} aria-hidden="true" />
            <span>Night Red</span>
          </button>
        </div>
      </div>

      <div className="hero-visual__screen">
        <img
          key={active.src}
          src={active.src}
          alt={active.alt}
          width={1024}
          height={575}
          fetchPriority="high"
        />
      </div>

      <figcaption className="hero-visual__caption">
        <span>Tangkapan Layar Aktual HILALONE v1.2.0</span>
        <span>{active.caption}</span>
      </figcaption>
    </figure>
  );
}
