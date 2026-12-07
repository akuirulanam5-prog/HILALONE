import { useEffect, useState } from "react";
import { ArrowUpRight, Download } from "lucide-react";
import { siteConfig } from "../data/siteConfig";

const NAV_ITEMS = [
  { href: "#beranda", id: "beranda", label: "Beranda" },
  { href: "#kemampuan", id: "kemampuan", label: "Kemampuan" },
] as const;

export function Navbar() {
  const [activeId, setActiveId] = useState<string>("beranda");

  useEffect(() => {
    const sections = NAV_ITEMS.map((item) => document.getElementById(item.id)).filter(
      (el): el is HTMLElement => el !== null
    );
    if (sections.length === 0 || typeof IntersectionObserver === "undefined") return;

    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((e) => e.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio);
        if (visible[0]?.target.id) {
          setActiveId(visible[0].target.id);
        }
      },
      { rootMargin: "-20% 0px -55% 0px", threshold: [0.1, 0.4] }
    );

    sections.forEach((sec) => observer.observe(sec));
    return () => observer.disconnect();
  }, []);

  return (
    <header className="navbar navbar--minimal">
      <div className="container navbar__inner">
        <a className="brand-link" href="#beranda" aria-label="Beranda HILALONE">
          <picture>
            <source srcSet="/branding/hilalone-icon-standard-96.webp" type="image/webp" />
            <img
              className="brand-link__logo"
              src="/branding/hilalone-icon-standard-96.png"
              alt="Ikon HILALONE"
              width={36}
              height={36}
            />
          </picture>
          <span className="brand-link__name">{siteConfig.appName}</span>
        </a>

        <nav className="nav-minimal" aria-label="Navigasi utama">
          <ul className="nav-minimal__list">
            {NAV_ITEMS.map((item) => (
              <li key={item.id}>
                <a
                  href={item.href}
                  className={`nav-minimal__link${activeId === item.id ? " is-active" : ""}`}
                  aria-current={activeId === item.id ? "location" : undefined}
                >
                  {item.label}
                </a>
              </li>
            ))}
            <li>
              <a
                href={siteConfig.githubUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="nav-minimal__link nav-minimal__link--ext"
              >
                <span>GitHub</span>
                <ArrowUpRight size={14} aria-hidden="true" />
              </a>
            </li>
          </ul>
        </nav>

        {siteConfig.downloadUrl ? (
          <a
            href={siteConfig.downloadUrl}
            download={siteConfig.installerFilename}
            rel="noopener noreferrer"
            className="btn btn--primary btn--sm nav-minimal__cta"
          >
            <Download size={15} aria-hidden="true" />
            <span>Unduh v{siteConfig.version}</span>
          </a>
        ) : null}
      </div>
    </header>
  );
}
