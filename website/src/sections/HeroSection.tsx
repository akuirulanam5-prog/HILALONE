import { useState } from "react";
import { ArrowUpRight, Check, Copy, Download } from "lucide-react";
import { siteConfig } from "../data/siteConfig";

export function HeroSection() {
  const [copiedSha, setCopiedSha] = useState(false);
  const [downloadStarted, setDownloadStarted] = useState(false);

  const handleCopySha = async () => {
    if (!siteConfig.sha256 || typeof navigator === "undefined" || !navigator.clipboard) return;
    try {
      await navigator.clipboard.writeText(siteConfig.sha256);
      setCopiedSha(true);
      window.setTimeout(() => setCopiedSha(false), 2200);
    } catch {
      setCopiedSha(false);
    }
  };

  const handleDownloadClick = () => {
    setDownloadStarted(true);
    window.setTimeout(() => setDownloadStarted(false), 4000);
  };

  return (
    <section id="beranda" className="hero-v3">
      <div className="container">
        <div className="hero-v3__frame">
          {/* Signature Astronomical Motion: Subtle slow orbit & crescent arc (unobtrusive) */}
          <div className="hero-v3__astro-bg" aria-hidden="true">
            <svg className="hero-v3__astro-svg" viewBox="0 0 640 420" fill="none">
              <circle className="hero-v3__orbit" cx="470" cy="175" r="142" />
              <circle className="hero-v3__orbit hero-v3__orbit--outer" cx="470" cy="175" r="206" />
              <path
                className="hero-v3__crescent"
                pathLength={100}
                d="M506 108 A74 74 0 1 0 506 242 A58 58 0 1 1 506 108 Z"
              />
              <g className="hero-v3__orbit-marker">
                <circle cx="612" cy="175" r="3" fill="#38bdf8" opacity="0.8" />
                <circle cx="612" cy="175" r="7" stroke="rgba(56,189,248,0.28)" strokeWidth="1" />
              </g>
            </svg>
          </div>

          <div className="hero-v3__header">
            <div className="hero-v3__brand hero-enter hero-enter--d1">
              <picture>
                <source srcSet="/branding/hilalone-icon-standard-96.webp" type="image/webp" />
                <img
                  src="/branding/hilalone-icon-standard-96.png"
                  alt="Logo HILALONE"
                  width={36}
                  height={36}
                  className="hero-v3__logo"
                />
              </picture>
              <span className="hero-v3__brand-name">{siteConfig.appName}</span>
              <span className="hero-v3__version">v{siteConfig.version}</span>
            </div>

            <h1 id="konten-judul" className="hero-v3__title hero-enter hero-enter--d2" tabIndex={-1}>
              Pemrosesan dan Analisis Citra Hilal.
            </h1>

            <p className="hero-v3__subtitle hero-enter hero-enter--d3">
              Aplikasi desktop Windows untuk pemrosesan citra deterministik, deteksi kandidat
              berbantuan AHD, dan analisis kuantitatif hilal.
            </p>

            <div className="hero-v3__actions hero-enter hero-enter--d4">
              {siteConfig.downloadUrl ? (
                <a
                  href={siteConfig.downloadUrl}
                  download={siteConfig.installerFilename}
                  rel="noopener noreferrer"
                  className="btn btn--primary hero-v3__cta"
                  onClick={handleDownloadClick}
                >
                  <Download size={17} aria-hidden="true" />
                  <span>Unduh untuk Windows</span>
                </a>
              ) : null}

              <a
                href={siteConfig.githubUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="btn btn--navy-outline hero-v3__secondary"
              >
                <span>Lihat di GitHub</span>
                <ArrowUpRight size={16} aria-hidden="true" className="hero-v3__arrow" />
              </a>
            </div>

            <div className="hero-v3__meta-strip hero-enter hero-enter--d5">
              <span>{siteConfig.supportedWindows}</span>
              {siteConfig.fileSize ? <span>· {siteConfig.fileSize}</span> : null}
              {siteConfig.sha256 ? (
                <button
                  type="button"
                  className="hero-v3__sha-btn"
                  onClick={handleCopySha}
                  title={`SHA-256: ${siteConfig.sha256}`}
                >
                  {copiedSha ? (
                    <>
                      <Check size={13} aria-hidden="true" />
                      <span>SHA-256 tersalin</span>
                    </>
                  ) : (
                    <>
                      <Copy size={13} aria-hidden="true" />
                      <span>Salin SHA-256</span>
                    </>
                  )}
                </button>
              ) : null}
              {downloadStarted ? (
                <span className="hero-v3__dl-note" role="status" aria-live="polite">
                  Unduhan installer dimulai…
                </span>
              ) : null}
            </div>
          </div>

          <figure className="hero-v3__visual hero-enter hero-enter--d5">
            <img
              src="/images/product/real-03-processing-result.webp"
              alt="Tangkapan layar antarmuka desktop HILALONE v1.2.0 menampilkan hasil pemrosesan citra hilal"
              width={1024}
              height={575}
              fetchPriority="high"
            />
          </figure>
        </div>
      </div>
    </section>
  );
}
