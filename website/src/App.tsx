import { Navbar } from "./components/Navbar";
import { ScrollProgressBar } from "./components/ScrollProgressBar";
import { useObservatoryMotion } from "./hooks/useScrollReveal";
import { AboutSection } from "./sections/AboutSection";
import { DownloadSection } from "./sections/DownloadSection";
import { ExploreHilaloneSection } from "./sections/ExploreHilaloneSection";
import { FaqSection } from "./sections/FaqSection";
import { FeaturesSection } from "./sections/FeaturesSection";
import { Footer } from "./sections/Footer";
import { HeroSection } from "./sections/HeroSection";
import { PreviewGallerySection } from "./sections/PreviewGallerySection";
import { QuantitativeSection } from "./sections/QuantitativeSection";
import { RoadmapSection } from "./sections/RoadmapSection";
import { ScientificIntegritySection } from "./sections/ScientificIntegritySection";
import { SpecificationsSection } from "./sections/SpecificationsSection";
import { WorkflowSection } from "./sections/WorkflowSection";

export function App() {
  useObservatoryMotion();

  return (
    <div className="app-shell">
      <ScrollProgressBar />
      <a className="skip-link visually-hidden" href="#konten-judul">
        Langsung ke konten utama
      </a>
      <Navbar />
      <main id="konten-utama">
        <HeroSection />
        <div className="reveal-section"><ExploreHilaloneSection /></div>
        <div className="reveal-section"><FeaturesSection /></div>
        <div className="reveal-section"><QuantitativeSection /></div>
        <div className="reveal-section"><WorkflowSection /></div>
        <div className="reveal-section"><PreviewGallerySection /></div>
        <div className="reveal-section"><AboutSection /></div>
        <div className="reveal-section"><ScientificIntegritySection /></div>
        <div className="reveal-section"><SpecificationsSection /></div>
        <div className="reveal-section"><RoadmapSection /></div>
        <div className="reveal-section"><DownloadSection /></div>
        <div className="reveal-section"><FaqSection /></div>
      </main>
      <Footer />
    </div>
  );
}

export default App;
