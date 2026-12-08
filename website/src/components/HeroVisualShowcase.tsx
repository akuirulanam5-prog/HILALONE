import { useRef, useState } from "react";
import { Crosshair, Moon, SunMedium } from "lucide-react";
import { useMorphIndicator } from "../hooks/useMorphIndicator";

type ShowcaseMode = "basic" | "ahd" | "night";

const MODE_ORDER: readonly ShowcaseMode[] = ["basic", "ahd", "night"];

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
  const [direction, setDirection] = useState<"none" | "next" | "prev">("none");
  const toggleGroupRef = useRef<HTMLDivElement | null>(null);
  const morph = useMorphIndicator(toggleGroupRef, mode);

  const active = SHOWCASE_MODES[mode];
  const iconWebp = "/branding/hilalone-icon-standard-96.webp";

  const handleSelectMode = (nextMode: ShowcaseMode) => {
    if (nextMode === mode) return;
    const prevIdx = MODE_ORDER.indexOf(mode);
    const nextIdx = MODE_ORDER.indexOf(nextMode);
    setDirection(nextIdx >= prevIdx ? "next" : "prev");
    setMode(nextMode);
  };

  const pushClass =
    direction === "next"
      ? " push-in--next"
      : direction === "prev"
      ? " push-in--prev"
      : "";

  return (
    <figure className={`hero-visual hero-visual--reveal${active.isNight ? " hero-visual--night" : ""}`}>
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

        <div
          ref={toggleGroupRef}
          className="theme-toggle-group theme-toggle-group--morph"
          role="group"
          aria-label="Pilih pratinjau antarmuka HILALONE"
        >
          {morph.ready ? (
            <span
              className="morph-pill morph-pill--hero"
              aria-hidden="true"
              style={{
                width: `${morph.width}px`,
                height: `${morph.height}px`,
                transform: `translate3d(${morph.x}px, ${morph.y}px, 0)`,
              }}
            />
          ) : null}

          <button
            type="button"
            className={`theme-toggle-btn${mode === "basic" ? " is-active" : ""}`}
            aria-pressed={mode === "basic"}
            onClick={() => handleSelectMode("basic")}
          >
            <SunMedium size={14} aria-hidden="true" />
            <span>BASIC</span>
          </button>
          <button
            type="button"
            className={`theme-toggle-btn${mode === "ahd" ? " is-active" : ""}`}
            aria-pressed={mode === "ahd"}
            onClick={() => handleSelectMode("ahd")}
          >
            <Crosshair size={14} aria-hidden="true" />
            <span>AHD</span>
          </button>
          <button
            type="button"
            className={`theme-toggle-btn${mode === "night" ? " is-active" : ""}`}
            aria-pressed={mode === "night"}
            onClick={() => handleSelectMode("night")}
          >
            <Moon size={14} aria-hidden="true" />
            <span>Night Red</span>
          </button>
        </div>
      </div>

      <div className="hero-visual__screen">
        <img
          key={active.src}
          className={`hero-visual__img${pushClass}`}
          src={active.src}
          alt={active.alt}
          width={1024}
          height={575}
          fetchPriority="high"
        />
      </div>

      <figcaption key={mode} className={`hero-visual__caption${pushClass}`}>
        <span>Tangkapan Layar Aktual HILALONE v1.2.0</span>
        <span>{active.caption}</span>
      </figcaption>
    </figure>
  );
}
