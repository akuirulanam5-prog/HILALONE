import { useEffect } from "react";

/**
 * Mengaktifkan one-shot scroll reveal via IntersectionObserver pada elemen `.reveal-section`
 * serta menjeda animasi latar saat tab browser tidak aktif (visibilitychange).
 */
export function useObservatoryMotion(): void {
  useEffect(() => {
    // 1. Pause dekorasi latar saat tab tersembunyi
    const handleVisibility = () => {
      document.body.classList.toggle("is-tab-hidden", document.hidden);
    };
    document.addEventListener("visibilitychange", handleVisibility);

    // 1b. Sticky navbar elevation state saat halaman digulir
    let scrollRaf = 0;
    const syncNavbarScroll = () => {
      scrollRaf = 0;
      const nav = document.querySelector<HTMLElement>(".navbar");
      if (nav) {
        nav.classList.toggle("is-scrolled", window.scrollY > 24);
      }
    };
    const handleScroll = () => {
      if (!scrollRaf) {
        scrollRaf = window.requestAnimationFrame(syncNavbarScroll);
      }
    };
    syncNavbarScroll();
    window.addEventListener("scroll", handleScroll, { passive: true });

    // 2. Scroll reveal satu kali per section
    const targets = Array.from(document.querySelectorAll<HTMLElement>(".reveal-section"));
    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (prefersReduced || typeof IntersectionObserver === "undefined") {
      targets.forEach((el) => el.classList.add("is-visible"));
      return () => {
        if (scrollRaf) window.cancelAnimationFrame(scrollRaf);
        window.removeEventListener("scroll", handleScroll);
        document.removeEventListener("visibilitychange", handleVisibility);
      };
    }

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        }
      },
      { threshold: 0.06, rootMargin: "0px 0px -40px 0px" }
    );

    targets.forEach((el) => observer.observe(el));

    // Pengaman: pastikan seluruh section tetap tampil meski observer tidak terpicu pada viewport ekstrem
    const safetyTimer = window.setTimeout(() => {
      targets.forEach((el) => {
        const rect = el.getBoundingClientRect();
        if (rect.top < window.innerHeight * 1.1) {
          el.classList.add("is-visible");
        }
      });
    }, 800);

    return () => {
      if (scrollRaf) window.cancelAnimationFrame(scrollRaf);
      window.removeEventListener("scroll", handleScroll);
      window.clearTimeout(safetyTimer);
      observer.disconnect();
      document.removeEventListener("visibilitychange", handleVisibility);
    };
  }, []);
}
