import { siteConfig } from "../data/siteConfig";

export function Footer() {
  return (
    <footer className="footer footer--minimal">
      <div className="container">
        <div className="footer-min__row">
          <div className="footer-min__brand">
            <div className="footer-min__title-line">
              <span className="footer-min__name">{siteConfig.appName}</span>
              <span className="footer-min__ver">v{siteConfig.version}</span>
            </div>
            <p className="footer-min__desc">
              Aplikasi desktop Windows untuk pemrosesan citra, deteksi berbantuan AHD, dan analisis
              kuantitatif hilal.
            </p>
          </div>

          <nav className="footer-min__links" aria-label="Tautan pendukung">
            <a href={siteConfig.githubUrl} target="_blank" rel="noopener noreferrer">
              GitHub
            </a>
            {siteConfig.releasePageUrl ? (
              <a href={siteConfig.releasePageUrl} target="_blank" rel="noopener noreferrer">
                Releases
              </a>
            ) : null}
            {siteConfig.manualUrl ? (
              <a
                href={siteConfig.manualUrl}
                download={siteConfig.manualFilename}
                rel="noopener noreferrer"
              >
                Panduan Pengguna (PDF)
              </a>
            ) : null}
            <a
              href={`${siteConfig.githubUrl}#readme`}
              target="_blank"
              rel="noopener noreferrer"
            >
              Dokumentasi
            </a>
          </nav>
        </div>

        <div className="footer-min__bottom">
          <span>
            &copy; {siteConfig.copyrightYear} {siteConfig.copyrightHolder}
          </span>
          <span>Windows 10/11 (64-bit)</span>
        </div>
      </div>
    </footer>
  );
}
