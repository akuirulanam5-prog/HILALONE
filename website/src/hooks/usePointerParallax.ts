import { useEffect, type RefObject } from "react";

/**
 * Memberikan efek pointer depth/parallax sangat halus berbasis GPU (`translate3d`)
 * pada perangkat desktop (fine pointer). Otomatis nonaktif pada mobile/touch,
 * `prefers-reduced-motion: reduce`, dan saat tab browser tidak aktif.
 */
export function usePointerParallax(
  containerRef: RefObject<HTMLElement | null>,
  targetRef: RefObject<HTMLElement | null>,
  maxOffsetPx = 7
): void {
  useEffect(() => {
    const container = containerRef.current;
    const target = targetRef.current;
    if (!container || !target || typeof window === "undefined") {
      return;
    }

    const reducedMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    const finePointer = window.matchMedia?.("(pointer: fine)").matches;
    if (reducedMotion || !finePointer) {
      return;
    }

    let rafId = 0;
    let nextX = 0;
    let nextY = 0;

    const applyTransform = () => {
      rafId = 0;
      target.style.transform = `translate3d(${nextX.toFixed(2)}px, ${nextY.toFixed(2)}px, 0)`;
    };

    const onPointerMove = (event: PointerEvent) => {
      if (document.hidden) return;
      const rect = container.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;
      const normX = ((event.clientX - rect.left) / rect.width - 0.5) * 2;
      const normY = ((event.clientY - rect.top) / rect.height - 0.5) * 2;
      nextX = Math.max(-1, Math.min(1, normX)) * maxOffsetPx;
      nextY = Math.max(-1, Math.min(1, normY)) * maxOffsetPx;
      if (!rafId) {
        rafId = window.requestAnimationFrame(applyTransform);
      }
    };

    const onPointerLeave = () => {
      nextX = 0;
      nextY = 0;
      if (!rafId) {
        rafId = window.requestAnimationFrame(applyTransform);
      }
    };

    container.addEventListener("pointermove", onPointerMove, { passive: true });
    container.addEventListener("pointerleave", onPointerLeave, { passive: true });

    return () => {
      if (rafId) {
        window.cancelAnimationFrame(rafId);
      }
      container.removeEventListener("pointermove", onPointerMove);
      container.removeEventListener("pointerleave", onPointerLeave);
      target.style.transform = "";
    };
  }, [containerRef, targetRef, maxOffsetPx]);
}
