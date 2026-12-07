import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type FocusEvent,
  type KeyboardEvent,
  type PointerEvent as ReactPointerEvent,
} from "react";
import {
  Activity,
  ChevronLeft,
  ChevronRight,
  Crosshair,
  Expand,
  Pause,
  Play,
  SlidersHorizontal,
} from "lucide-react";
import { ScreenshotLightbox } from "../components/ScreenshotLightbox";
import type { ScreenshotItem } from "../data/hilaloneData";
import { useReducedMotion } from "../hooks/useReducedMotion";

interface CapabilitySlide {
  readonly id: "processing" | "ahd" | "quantitative";
  readonly tabLabel: string;
  readonly title: string;
  readonly description: string;
  readonly src: string;
  readonly alt: string;
  readonly caption: string;
}

const CAPABILITIES: readonly CapabilitySlide[] = [
  {
    id: "processing",
    tabLabel: "Image Processing",
    title: "Image Processing",
    description:
      "Pemrosesan citra deterministik berbasis workflow BASIC: stacking multi-frame tanpa alignment otomatis, kalibrasi flat-field opsional, background extraction, dan penguatan kontras terkontrol dengan menjaga data linear asli tetap utuh.",
    src: "/images/product/real-03-processing-result.webp",
    alt: "Tangkapan layar aktual pemrosesan citra otomatis BASIC pada HILALONE v1.2.0 menggunakan 300 frame moon.avi",
    caption: "Workflow BASIC — 300 frame moon.avi (Flat-Field, Auto RBF, CLAHE)",
  },
  {
    id: "ahd",
    tabLabel: "Automatic Hilal Detection (AHD)",
    title: "Automatic Hilal Detection (AHD)",
    description:
      "Deteksi kandidat hilal lokal berbasis CPU yang menandai wilayah kandidat pada citra hasil pemrosesan untuk membantu inspeksi visual. Keputusan akhir tetap berada di tangan pengamat.",
    src: "/images/product/real-04-ahd-detection.webp",
    alt: "Tangkapan layar aktual deteksi kandidat hilal berbantuan AHD pada HILALONE v1.2.0",
    caption: "Deteksi kandidat berbantuan AHD (YOLO11n CPU) — verifikasi manusia tetap diperlukan",
  },
  {
    id: "quantitative",
    tabLabel: "Quantitative Analysis",
    title: "Quantitative Analysis",
    description:
      "Pengukuran ilmiah terpadu dalam satu workspace: analisis fotometri SNR/CNR (Phase 1), segmentasi morfometri dan profil ketebalan sabit (Phase 2), serta fitting geometri lingkaran dan kelengkungan busur (Phase 3) dengan ekspor CSV, JSON, dan PNG.",
    src: "/images/product/real-quant-phase3-geometry.webp",
    alt: "Tangkapan layar aktual workspace Quantitative Analysis (Phase 1–3) pada HILALONE v1.2.0",
    caption: "Workspace Quantitative Analysis — Fotometri, Morfometri & Geometri (Phase 1–3)",
  },
];

const CAPABILITY_ICONS = {
  processing: SlidersHorizontal,
  ahd: Crosshair,
  quantitative: Activity,
} as const;

const AUTOPLAY_MS = 6500;

export function ProductShowcaseSection() {
  const prefersReducedMotion = useReducedMotion();
  const rootRef = useRef<HTMLDivElement | null>(null);

  const [activeIndex, setActiveIndex] = useState(0);
  const [inViewport, setInViewport] = useState(false);
  const [isHovered, setIsHovered] = useState(false);
  const [isFocused, setIsFocused] = useState(false);
  const [isTabHidden, setIsTabHidden] = useState<boolean>(
    () => typeof document !== "undefined" && document.hidden
  );
  const [isManualPaused, setIsManualPaused] = useState(false);
  const [cycleKey, setCycleKey] = useState(0);
  const [lightboxIdx, setLightboxIdx] = useState<number | null>(null);

  // Touch swipe state
  const pointerStartRef = useRef<{ x: number; y: number } | null>(null);
  const count = CAPABILITIES.length;

  const selectIndex = useCallback(
    (next: number) => {
      const wrapped = ((next % count) + count) % count;
      setActiveIndex(wrapped);
      setCycleKey((k) => k + 1);
    },
    [count]
  );

  const goNext = useCallback(() => selectIndex(activeIndex + 1), [activeIndex, selectIndex]);
  const goPrev = useCallback(() => selectIndex(activeIndex - 1), [activeIndex, selectIndex]);

  useEffect(() => {
    const el = rootRef.current;
    if (!el || typeof IntersectionObserver === "undefined") {
      setInViewport(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0]) setInViewport(entries[0].isIntersecting);
      },
      { threshold: 0.25 }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const onVisibility = () => setIsTabHidden(document.hidden);
    document.addEventListener("visibilitychange", onVisibility);
    return () => document.removeEventListener("visibilitychange", onVisibility);
  }, []);

  const isPlaying =
    !prefersReducedMotion &&
    inViewport &&
    !isHovered &&
    !isFocused &&
    !isTabHidden &&
    !isManualPaused &&
    lightboxIdx === null;

  useEffect(() => {
    if (!isPlaying) return;
    const timer = window.setTimeout(() => {
      setActiveIndex((prev) => (prev + 1) % count);
      setCycleKey((k) => k + 1);
    }, AUTOPLAY_MS);
    return () => window.clearTimeout(timer);
  }, [isPlaying, activeIndex, cycleKey, count]);

  const lightboxItems = useMemo<readonly ScreenshotItem[]>(
    () =>
      CAPABILITIES.map((c) => ({
        id: c.id,
        title: c.title,
        category: "HILALONE v1.2.0",
        caption: c.description,
        alt: c.alt,
        src800: c.src,
        src1600: c.src,
        isSyntheticSample: false,
      })),
    []
  );

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "ArrowRight") {
      event.preventDefault();
      goNext();
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      goPrev();
    }
  };

  const handleBlurCapture = (event: FocusEvent<HTMLDivElement>) => {
    if (!event.currentTarget.contains(event.relatedTarget as Node | null)) {
      setIsFocused(false);
    }
  };

  const handlePointerDown = (event: ReactPointerEvent<HTMLDivElement>) => {
    pointerStartRef.current = { x: event.clientX, y: event.clientY };
  };

  const handlePointerUp = (event: ReactPointerEvent<HTMLDivElement>) => {
    const start = pointerStartRef.current;
    pointerStartRef.current = null;
    if (!start) return;
    const dx = event.clientX - start.x;
    const dy = event.clientY - start.y;
    if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy)) {
      if (dx < 0) goNext();
      else goPrev();
    }
  };

  const active = CAPABILITIES[activeIndex];

  return (
    <section id="kemampuan" className="showcase-section reveal-section">
      <div className="container">
        <header className="showcase-head">
          <p className="showcase-head__eyebrow">Kemampuan Utama</p>
          <h2 className="showcase-head__title">Tiga Tahap dalam Satu Aplikasi Desktop</h2>
        </header>

        <div
          ref={rootRef}
          className="showcase-stage"
          role="region"
          aria-roledescription="carousel"
          aria-label="Showcase kemampuan utama HILALONE"
          onKeyDown={handleKeyDown}
          onMouseEnter={() => setIsHovered(true)}
          onMouseLeave={() => setIsHovered(false)}
          onFocusCapture={() => setIsFocused(true)}
          onBlurCapture={handleBlurCapture}
        >
          {/* Tab Switcher + Minimal Controls */}
          <div className="showcase-toolbar">
            <div className="showcase-tabs" role="tablist" aria-label="Pilih kemampuan HILALONE">
              {CAPABILITIES.map((item, idx) => {
                const IconComp = CAPABILITY_ICONS[item.id];
                const selected = idx === activeIndex;
                return (
                  <button
                    key={item.id}
                    type="button"
                    role="tab"
                    id={`tab-${item.id}`}
                    aria-selected={selected}
                    aria-controls={`panel-${item.id}`}
                    className={`showcase-tab${selected ? " is-active" : ""}`}
                    onClick={() => selectIndex(idx)}
                  >
                    <IconComp size={15} aria-hidden="true" />
                    <span>{item.tabLabel}</span>
                  </button>
                );
              })}
            </div>

            <div className="showcase-controls">
              <button
                type="button"
                className="showcase-ctrl-btn"
                onClick={() => setIsManualPaused((p) => !p)}
                disabled={prefersReducedMotion}
                aria-label={
                  isManualPaused || prefersReducedMotion
                    ? "Lanjutkan pergantian otomatis"
                    : "Jeda pergantian otomatis"
                }
                title={isManualPaused || prefersReducedMotion ? "Putar otomatis" : "Jeda"}
              >
                {isManualPaused || prefersReducedMotion ? (
                  <Play size={14} aria-hidden="true" />
                ) : (
                  <Pause size={14} aria-hidden="true" />
                )}
              </button>
              <button
                type="button"
                className="showcase-ctrl-btn"
                onClick={goPrev}
                aria-label="Fitur sebelumnya"
                title="Sebelumnya"
              >
                <ChevronLeft size={16} aria-hidden="true" />
              </button>
              <button
                type="button"
                className="showcase-ctrl-btn"
                onClick={goNext}
                aria-label="Fitur berikutnya"
                title="Berikutnya"
              >
                <ChevronRight size={16} aria-hidden="true" />
              </button>
            </div>
          </div>

          {/* Thin Autoplay Progress */}
          <div className="showcase-progress" aria-hidden="true">
            {!prefersReducedMotion ? (
              <div
                key={`${activeIndex}-${cycleKey}`}
                className={`showcase-progress__bar${isPlaying ? " is-running" : " is-paused"}`}
                style={{ animationDuration: `${AUTOPLAY_MS}ms` }}
              />
            ) : (
              <div
                className="showcase-progress__static"
                style={{ transform: `scaleX(${(activeIndex + 1) / count})` }}
              />
            )}
          </div>

          {/* Integrated Visual + Copy Panel */}
          <div
            id={`panel-${active.id}`}
            role="tabpanel"
            aria-labelledby={`tab-${active.id}`}
            className="showcase-body"
            onPointerDown={handlePointerDown}
            onPointerUp={handlePointerUp}
          >
            <div className="showcase-media-wrap">
              <button
                type="button"
                className="showcase-media-btn"
                onClick={() => setLightboxIdx(activeIndex)}
                aria-label={`Perbesar tangkapan layar ${active.title}`}
              >
                <img
                  key={active.src}
                  className="showcase-media-img"
                  src={active.src}
                  alt={active.alt}
                  width={1024}
                  height={575}
                  loading="eager"
                  decoding="async"
                />
                <span className="showcase-zoom-hint" aria-hidden="true">
                  <Expand size={14} />
                  <span>Perbesar</span>
                </span>
              </button>
            </div>

            <div key={active.id} className="showcase-caption-bar">
              <div>
                <h3 className="showcase-caption-title">{active.title}</h3>
                <p className="showcase-caption-desc">{active.description}</p>
              </div>

              <div className="showcase-dots" aria-label="Indikator fitur aktif">
                {CAPABILITIES.map((item, idx) => (
                  <button
                    key={item.id}
                    type="button"
                    className={`showcase-dot${idx === activeIndex ? " is-active" : ""}`}
                    aria-label={`Tampilkan ${item.title}`}
                    aria-pressed={idx === activeIndex}
                    onClick={() => selectIndex(idx)}
                  />
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>

      <ScreenshotLightbox
        items={lightboxItems}
        activeIndex={lightboxIdx}
        onClose={() => setLightboxIdx(null)}
        onChangeIndex={(next) => {
          setLightboxIdx(next);
          selectIndex(next);
        }}
      />
    </section>
  );
}
