import { useCallback, useEffect, useState, type RefObject } from "react";

export interface MorphIndicatorStyle {
  readonly x: number;
  readonly y: number;
  readonly width: number;
  readonly height: number;
  readonly ready: boolean;
}

/**
 * Mengukur koordinat relatif elemen aktif di dalam container untuk
 * shared-element MORPH indicator berbasis GPU (`translate3d`).
 */
export function useMorphIndicator(
  containerRef: RefObject<HTMLElement | null>,
  activeKey: string | number,
  activeSelector = ".is-active"
): MorphIndicatorStyle {
  const [style, setStyle] = useState<MorphIndicatorStyle>({
    x: 0,
    y: 0,
    width: 0,
    height: 0,
    ready: false,
  });

  const measure = useCallback(() => {
    const container = containerRef.current;
    if (!container) return;
    const activeEl = container.querySelector<HTMLElement>(activeSelector);
    if (!activeEl) {
      setStyle((prev) => (prev.ready ? { ...prev, ready: false } : prev));
      return;
    }

    const cRect = container.getBoundingClientRect();
    const aRect = activeEl.getBoundingClientRect();
    if (aRect.width <= 0 || aRect.height <= 0) return;

    const x = aRect.left - cRect.left;
    const y = aRect.top - cRect.top;
    setStyle({
      x,
      y,
      width: aRect.width,
      height: aRect.height,
      ready: true,
    });
  }, [containerRef, activeSelector]);

  useEffect(() => {
    measure();
    const rafId = window.requestAnimationFrame(measure);

    const container = containerRef.current;
    let ro: ResizeObserver | null = null;
    if (container && typeof ResizeObserver !== "undefined") {
      ro = new ResizeObserver(() => measure());
      ro.observe(container);
    }

    window.addEventListener("resize", measure, { passive: true });
    return () => {
      window.cancelAnimationFrame(rafId);
      ro?.disconnect();
      window.removeEventListener("resize", measure);
    };
  }, [containerRef, activeKey, measure]);

  return style;
}
