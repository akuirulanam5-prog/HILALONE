import { Navbar } from "./components/Navbar";
import { ScrollProgressBar } from "./components/ScrollProgressBar";
import { useObservatoryMotion } from "./hooks/useScrollReveal";
import { Footer } from "./sections/Footer";
import { HeroSection } from "./sections/HeroSection";
import { ProductShowcaseSection } from "./sections/ProductShowcaseSection";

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
        <ProductShowcaseSection />
      </main>
      <Footer />
    </div>
  );
}

export default App;
