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
import { ChevronLeft, ChevronRight, Expand, Pause, Play } from "lucide-react";
import { useReducedMotion } from "../hooks/useReducedMotion";
import { ScreenshotLightbox } from "./ScreenshotLightbox";
import type { ScreenshotItem } from "../data/hilaloneData";

export interface CarouselSlide {
  readonly id: string;
  readonly tag: string;
  readonly title: string;
  readonly description: string;
  readonly src: string;
  readonly alt: string;
}

interface ProductScreenshotCarouselProps {
  readonly slides: readonly CarouselSlide[];
  readonly intervalMs?: number;
}

const DEFAULT_INTERVAL_MS = 6000;

export function ProductScreenshotCarousel({
  slides,
  intervalMs = DEFAULT_INTERVAL_MS,
}: ProductScreenshotCarouselProps) {
  const prefersReducedMotion = useReducedMotion();
  const rootRef = useRef<HTMLDivElement | null>(null);

  const [activeIndex, setActiveIndex] = useState(0);
  const [pushDir, setPushDir] = useState<"next" | "prev">("next");
  const [inViewport, setInViewport] = useState(false);
  const [isHovered, setIsHovered] = useState(false);
  const [isFocused, setIsFocused] = useState(false);
  const [isTabHidden, setIsTabHidden] = useState<boolean>(
    () => typeof document !== "undefined" && document.hidden
  );
  const [isManualPaused, setIsManualPaused] = useState(false);
  const [progressCycle, setProgressCycle] = useState(0);
  const [lightboxIdx, setLightboxIdx] = useState<number | null>(null);

  // Touch / pointer swipe state (interruptible, respects vertical scroll)
  const [dragOffsetPx, setDragOffsetPx] = useState(0);
  const [isDragging, setIsDragging] = useState(false);
  const pointerStartRef = useRef<{
    id: number;
    x: number;
    y: number;
    time: number;
    lockedAxis: "x" | "y" | null;
  } | null>(null);

  const count = slides.length;

  const goToSlide = useCallback(
    (nextIndex: number, explicitDir?: "next" | "prev") => {
      if (count === 0) return;
      const wrapped = ((nextIndex % count) + count) % count;
      setPushDir(explicitDir ?? (wrapped >= activeIndex ? "next" : "prev"));
      setActiveIndex(wrapped);
      setProgressCycle((c) => c + 1);
    },
    [count, activeIndex]
  );

  const goNext = useCallback(() => goToSlide(activeIndex + 1, "next"), [activeIndex, goToSlide]);
  const goPrev = useCallback(() => goToSlide(activeIndex - 1, "prev"), [activeIndex, goToSlide]);

  // 1. Viewport detection: autoplay runs ONLY when carousel is in viewport
  useEffect(() => {
    const el = rootRef.current;
    if (!el || typeof IntersectionObserver === "undefined") {
      setInViewport(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        const entry = entries[0];
        if (entry) {
          setInViewport(entry.isIntersecting);
        }
      },
      { threshold: 0.25 }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  // 2. Visibility detection: pause when browser tab is hidden
  useEffect(() => {
    const onVisibility = () => setIsTabHidden(document.hidden);
    document.addEventListener("visibilitychange", onVisibility);
    return () => document.removeEventListener("visibilitychange", onVisibility);
  }, []);

  // Single authoritative autoplay condition
  const isPlaying =
    !prefersReducedMotion &&
    inViewport &&
    !isHovered &&
    !isFocused &&
    !isTabHidden &&
    !isDragging &&
    !isManualPaused &&
    lightboxIdx === null &&
    count > 1;

  // 3. Single timer autoplay loop (no duplicate timers, auto-reset on manual navigation)
  useEffect(() => {
    if (!isPlaying) return;
    const timer = window.setTimeout(() => {
      setActiveIndex((prev) => (prev + 1) % count);
      setProgressCycle((c) => c + 1);
    }, intervalMs);
    return () => window.clearTimeout(timer);
  }, [isPlaying, activeIndex, progressCycle, intervalMs, count]);

  // 4. Smart neighbor preloading (active + prev + next only)
  const preloadSet = useMemo(() => {
    const prev = (activeIndex - 1 + count) % count;
    const next = (activeIndex + 1) % count;
    return new Set([prev, activeIndex, next]);
  }, [activeIndex, count]);

  // Adapt slides to existing ScreenshotLightbox interface (zero duplication)
  const lightboxItems = useMemo<readonly ScreenshotItem[]>(
    () =>
      slides.map((s) => ({
        id: s.id,
        title: s.title,
        category: s.tag,
        caption: s.description,
        alt: s.alt,
        src800: s.src,
        src1600: s.src,
        isSyntheticSample: false,
      })),
    [slides]
  );

  // 5. Keyboard navigation (ArrowLeft / ArrowRight / Space pause)
  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "ArrowRight") {
      event.preventDefault();
      goNext();
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      goPrev();
    }
  };

  const handleFocusCapture = () => setIsFocused(true);
  const handleBlurCapture = (event: FocusEvent<HTMLDivElement>) => {
    if (!event.currentTarget.contains(event.relatedTarget as Node | null)) {
      setIsFocused(false);
    }
  };

  // 6. Interruptible Touch / Pointer Swipe with directional locking
  const handlePointerDown = (event: ReactPointerEvent<HTMLDivElement>) => {
    if (event.pointerType === "mouse" && event.button !== 0) return;
    pointerStartRef.current = {
      id: event.pointerId,
      x: event.clientX,
      y: event.clientY,
      time: performance.now(),
      lockedAxis: null,
    };
  };

  const handlePointerMove = (event: ReactPointerEvent<HTMLDivElement>) => {
    const start = pointerStartRef.current;
    if (!start || start.id !== event.pointerId) return;

    const dx = event.clientX - start.x;
    const dy = event.clientY - start.y;

    if (!start.lockedAxis) {
      if (Math.abs(dx) < 8 && Math.abs(dy) < 8) return;
      start.lockedAxis = Math.abs(dx) >= Math.abs(dy) ? "x" : "y";
      if (start.lockedAxis === "x") {
        setIsDragging(true);
        try {
          event.currentTarget.setPointerCapture(event.pointerId);
        } catch {
          // Ignore capture errors on synthetic events
        }
      }
    }

    if (start.lockedAxis === "x") {
      // Gentle boundary damping
      setDragOffsetPx(dx * 0.85);
    }
  };

  const finishPointer = (event: ReactPointerEvent<HTMLDivElement>) => {
    const start = pointerStartRef.current;
    if (!start || start.id !== event.pointerId) return;

    if (start.lockedAxis === "x") {
      const dx = event.clientX - start.x;
      const elapsed = Math.max(16, performance.now() - start.time);
      const velocity = Math.abs(dx) / elapsed; // px/ms

      if (Math.abs(dx) >= 52 || velocity >= 0.38) {
        if (dx < 0) goNext();
        else goPrev();
      }
      try {
        event.currentTarget.releasePointerCapture(event.pointerId);
      } catch {
        // Ignore release errors
      }
    }

    pointerStartRef.current = null;
    setIsDragging(false);
    setDragOffsetPx(0);
  };

  const activeSlide = slides[activeIndex];
  if (!activeSlide) return null;

  return (
    <div
      ref={rootRef}
      className="explore-carousel"
      role="region"
      aria-roledescription="carousel"
      aria-label="Explore HILALONE — Galeri Otomatis Tangkapan Layar Aplikasi"
      tabIndex={0}
      onKeyDown={handleKeyDown}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      onFocusCapture={handleFocusCapture}
      onBlurCapture={handleBlurCapture}
    >
      {/* Top Status & Controls Bar */}
      <div className="explore-carousel__bar">
        <div className="explore-carousel__meta">
          <span className="explore-carousel__index">
            {String(activeIndex + 1).padStart(2, "0")} / {String(count).padStart(2, "0")}
          </span>
          <span className="explore-carousel__tag">{activeSlide.tag}</span>
        </div>

        <div className="explore-carousel__controls">
          <button
            type="button"
            className="carousel-icon-btn"
            onClick={() => setIsManualPaused((p) => !p)}
            aria-label={isManualPaused || prefersReducedMotion ? "Lanjutkan pemutaran otomatis" : "Jeda pemutaran otomatis"}
            title={isManualPaused || prefersReducedMotion ? "Play autoplay" : "Pause autoplay"}
            disabled={prefersReducedMotion}
          >
            {isManualPaused || prefersReducedMotion ? (
              <Play size={15} aria-hidden="true" />
            ) : (
              <Pause size={15} aria-hidden="true" />
            )}
          </button>

          <button
            type="button"
            className="carousel-icon-btn"
            onClick={goPrev}
            aria-label="Slide sebelumnya"
            title="Sebelumnya (Panah Kiri)"
          >
            <ChevronLeft size={17} aria-hidden="true" />
          </button>

          <button
            type="button"
            className="carousel-icon-btn"
            onClick={goNext}
            aria-label="Slide berikutnya"
            title="Berikutnya (Panah Kanan)"
          >
            <ChevronRight size={17} aria-hidden="true" />
          </button>
        </div>
      </div>

      {/* Sliding Viewport */}
      <div
        className={`explore-carousel__viewport${isDragging ? " is-dragging" : ""}`}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={finishPointer}
        onPointerCancel={finishPointer}
      >
        <div
          className="explore-carousel__track"
          style={{
            transform: `translate3d(calc(${-activeIndex * 100}% + ${dragOffsetPx}px), 0, 0)`,
          }}
        >
          {slides.map((slide, idx) => {
            const isActive = idx === activeIndex;
            const shouldEagerLoad = preloadSet.has(idx);
            return (
              <div
                key={slide.id}
                className={`explore-carousel__slide${isActive ? " is-active" : ""}`}
                role="group"
                aria-roledescription="slide"
                aria-label={`Slide ${idx + 1} dari ${count}: ${slide.title}`}
                aria-hidden={!isActive}
              >
                <button
                  type="button"
                  className="explore-carousel__frame-btn"
                  tabIndex={isActive ? 0 : -1}
                  onClick={() => {
                    if (Math.abs(dragOffsetPx) < 6) {
                      setLightboxIdx(idx);
                    }
                  }}
                  aria-label={`Perbesar tangkapan layar ${slide.title}`}
                >
                  <img
                    src={slide.src}
                    alt={slide.alt}
                    width={1024}
                    height={575}
                    loading={shouldEagerLoad ? "eager" : "lazy"}
                    decoding="async"
                    draggable={false}
                  />
                  <span className="explore-carousel__zoom-pill" aria-hidden="true">
                    <Expand size={14} />
                    <span>Perbesar</span>
                  </span>
                </button>
              </div>
            );
          })}
        </div>
      </div>

      {/* Thin Animated Progress Indicator */}
      <div className="explore-carousel__progress-track" aria-hidden="true">
        {!prefersReducedMotion ? (
          <div
            key={`${activeIndex}-${progressCycle}`}
            className={`explore-carousel__progress-fill${isPlaying ? " is-running" : " is-paused"}`}
            style={{ animationDuration: `${intervalMs}ms` }}
          />
        ) : (
          <div
            className="explore-carousel__progress-static"
            style={{ transform: `scaleX(${(activeIndex + 1) / count})` }}
          />
        )}
      </div>

      {/* Caption & Navigation Dots */}
      <div className="explore-carousel__footer">
        <div
          key={activeSlide.id}
          className={`explore-carousel__copy push-in--${pushDir}`}
        >
          <h3 className="explore-carousel__title">{activeSlide.title}</h3>
          <p className="explore-carousel__desc">{activeSlide.description}</p>
        </div>

        <div className="explore-carousel__dots" role="tablist" aria-label="Pilih slide tangkapan layar">
          {slides.map((slide, idx) => {
            const isSelected = idx === activeIndex;
            return (
              <button
                key={slide.id}
                type="button"
                role="tab"
                aria-selected={isSelected}
                aria-label={`Tampilkan slide ${idx + 1}: ${slide.title}`}
                title={slide.title}
                className={`explore-carousel__dot${isSelected ? " is-active" : ""}`}
                onClick={() => goToSlide(idx)}
              />
            );
          })}
        </div>
      </div>

      <ScreenshotLightbox
        items={lightboxItems}
        activeIndex={lightboxIdx}
        onClose={() => setLightboxIdx(null)}
        onChangeIndex={(next) => {
          setLightboxIdx(next);
          goToSlide(next);
        }}
      />
    </div>
  );
}
