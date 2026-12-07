import { useEffect, useRef, useState } from "react";
import { useReducedMotion } from "../hooks/useReducedMotion";

interface ScientificVizMiniProps {
  readonly phase: "phase1" | "phase2" | "phase3";
}

const CURVATURE_POINTS = [
  { id: "p1", label: "Ujung A (15%)", x: 24, y: 54, kappa: "0.00148 rad/px" },
  { id: "p2", label: "Tengah Busur (50%)", x: 112, y: 30, kappa: "0.00159 rad/px" },
  { id: "p3", label: "Ujung B (85%)", x: 196, y: 50, kappa: "0.00151 rad/px" },
] as const;

export function ScientificVizMini({ phase }: ScientificVizMiniProps) {
  const prefersReducedMotion = useReducedMotion();
  const rootRef = useRef<HTMLDivElement | null>(null);
  const [inView, setInView] = useState(false);
  const [isHovered, setIsHovered] = useState(false);
  const [selectedPoint, setSelectedPoint] = useState<number>(1);

  // Mulai animasi tepat saat visualisasi masuk ke area pandang (scroll)
  useEffect(() => {
    const el = rootRef.current;
    if (!el || typeof IntersectionObserver === "undefined") {
      setInView(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0]) {
          setInView(entries[0].isIntersecting);
        }
      },
      { threshold: 0.3 }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, [phase]);

  // Pada Phase 3: sorot titik profil kelengkungan secara otomatis saat terlihat (jeda saat hover/reduced-motion)
  useEffect(() => {
    if (phase !== "phase3" || !inView || isHovered || prefersReducedMotion) return;
    const timer = window.setInterval(() => {
      if (!document.hidden) {
        setSelectedPoint((prev) => (prev + 1) % CURVATURE_POINTS.length);
      }
    }, 2600);
    return () => window.clearInterval(timer);
  }, [phase, inView, isHovered, prefersReducedMotion]);

  const activePt = CURVATURE_POINTS[selectedPoint] ?? CURVATURE_POINTS[1];
  const stateClass = `sci-viz${inView ? " is-in-view" : ""}`;

  if (phase === "phase1") {
    return (
      <div
        ref={rootRef}
        className={stateClass}
        aria-label="Ilustrasi kurva distribusi fotometri sinyal dan latar langit"
      >
        <div className="sci-viz__head">
          <span className="sci-viz__label">ILUSTRASI DISTRIBUSI FOTOMETRI</span>
          <span className="sci-viz__unit">Satuan: ADU linear · Contoh sampel</span>
        </div>
        <svg className="sci-viz__svg" viewBox="0 0 320 96" fill="none">
          <line x1="16" y1="80" x2="304" y2="80" stroke="rgba(148,179,219,0.28)" strokeWidth="1" />
          {/* Gentle scanning probe line */}
          <line className="sci-viz__scan" x1="24" y1="16" x2="24" y2="80" />
          {/* Sky Background distribution */}
          <path
            className="sci-viz__draw sci-viz__draw--bg"
            pathLength={100}
            d="M24 80 C48 80 62 22 92 22 C122 22 138 80 166 80"
          />
          {/* Signal ROI distribution */}
          <path
            className="sci-viz__draw sci-viz__draw--sig"
            pathLength={100}
            d="M150 80 C182 80 198 34 228 34 C258 34 274 80 298 80"
          />
          {/* Median BG marker */}
          <line x1="92" y1="16" x2="92" y2="80" stroke="#93c5fd" strokeDasharray="3 3" strokeWidth="1.2" />
          <circle className="sci-viz__pulse" cx="92" cy="22" r="3" fill="#93c5fd" />
          {/* Mean Signal marker */}
          <line x1="228" y1="24" x2="228" y2="80" stroke="#38bdf8" strokeDasharray="3 3" strokeWidth="1.2" />
          <circle className="sci-viz__pulse sci-viz__pulse--delay" cx="228" cy="34" r="3.4" fill="#38bdf8" />
          <text x="92" y="12" fill="#94a3b8" fontSize="8.5" textAnchor="middle" fontFamily="monospace">
            μ_b (Sky BG)
          </text>
          <text x="228" y="18" fill="#38bdf8" fontSize="8.5" textAnchor="middle" fontFamily="monospace">
            μ_s (Signal · 5.58 σ)
          </text>
        </svg>
      </div>
    );
  }

  if (phase === "phase2") {
    return (
      <div
        ref={rootRef}
        className={stateClass}
        aria-label="Ilustrasi kontur sabit, centerline, dan irisan ketebalan morfometri"
      >
        <div className="sci-viz__head">
          <span className="sci-viz__label">ILUSTRASI CENTERLINE &amp; KETEBALAN</span>
          <span className="sci-viz__unit">Satuan: piksel (px) · Contoh sampel</span>
        </div>
        <svg className="sci-viz__svg" viewBox="0 0 320 96" fill="none">
          {/* Crescent mask overlay */}
          <path
            className="sci-viz__mask"
            d="M46 28 Q160 88 274 28 Q160 66 46 28 Z"
            fill="rgba(56, 189, 248, 0.2)"
            stroke="rgba(125, 211, 252, 0.55)"
            strokeWidth="1.1"
          />
          {/* Centerline drawn */}
          <path
            className="sci-viz__draw sci-viz__draw--sig"
            pathLength={100}
            d="M52 30 Q160 76 268 30"
          />
          {/* Traveling centerline pulse highlight */}
          <path
            className="sci-viz__flow"
            pathLength={100}
            d="M52 30 Q160 76 268 30"
          />
          {/* Cross-section markers */}
          <line className="sci-viz__slice" x1="108" y1="43" x2="102" y2="57" stroke="#f3cd7a" strokeWidth="1.4" />
          <line className="sci-viz__slice sci-viz__slice--b" x1="160" y1="53" x2="160" y2="69" stroke="#f3cd7a" strokeWidth="1.4" />
          <line className="sci-viz__slice sci-viz__slice--c" x1="212" y1="43" x2="218" y2="57" stroke="#f3cd7a" strokeWidth="1.4" />
          <circle className="sci-viz__pulse" cx="52" cy="30" r="3" fill="#34d399" />
          <circle className="sci-viz__pulse sci-viz__pulse--delay" cx="268" cy="30" r="3" fill="#fb923c" />
          <text x="44" y="22" fill="#34d399" fontSize="8.5" fontFamily="monospace">A</text>
          <text x="272" y="22" fill="#fb923c" fontSize="8.5" fontFamily="monospace">B</text>
          <text x="160" y="88" fill="#94a3b8" fontSize="8.5" textAnchor="middle" fontFamily="monospace">
            Cross-section width profile (px)
          </text>
        </svg>
      </div>
    );
  }

  return (
    <div
      ref={rootRef}
      className={stateClass}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
      aria-label="Ilustrasi circle fitting, chord, sagitta, dan profil kelengkungan lokal"
    >
      <div className="sci-viz__head">
        <span className="sci-viz__label">ILUSTRASI GEOMETRI &amp; KELENGKUNGAN</span>
        <span className="sci-viz__unit">{activePt.label}: {activePt.kappa}</span>
      </div>
      <div className="sci-viz__dual">
        <svg className="sci-viz__svg" viewBox="0 0 180 96" fill="none">
          {/* Fitted circle outline */}
          <circle cx="90" cy="48" r="36" stroke="rgba(148,179,219,0.22)" strokeDasharray="3 4" strokeWidth="1" />
          {/* Fitted arc */}
          <path className="sci-viz__draw sci-viz__draw--sig" pathLength={100} d="M58 64 A36 36 0 0 0 122 64" />
          {/* Center, Animated Sweeping Radius, Chord & Sagitta */}
          <g className="sci-viz__radius-sweep">
            <line x1="90" y1="48" x2="122" y2="64" stroke="#93c5fd" strokeWidth="1.2" />
            <circle cx="122" cy="64" r="2.2" fill="#93c5fd" />
          </g>
          <circle className="sci-viz__pulse" cx="90" cy="48" r="2.6" fill="#38bdf8" />
          <line x1="58" y1="64" x2="122" y2="64" stroke="#f3cd7a" strokeWidth="1.1" />
          <line x1="90" y1="64" x2="90" y2="84" stroke="#34d399" strokeWidth="1.3" />
          <text x="90" y="40" fill="#94a3b8" fontSize="8" textAnchor="middle" fontFamily="monospace">O · 90.83°</text>
          <text x="114" y="54" fill="#93c5fd" fontSize="7.5" fontFamily="monospace">R</text>
          <text x="90" y="94" fill="#34d399" fontSize="7.5" textAnchor="middle" fontFamily="monospace">chord / sagitta</text>
        </svg>

        <svg className="sci-viz__svg" viewBox="0 0 220 96" fill="none">
          <line x1="16" y1="76" x2="208" y2="76" stroke="rgba(148,179,219,0.25)" strokeWidth="1" />
          <path
            className="sci-viz__draw sci-viz__draw--gold"
            pathLength={100}
            d="M24 54 C64 38 90 30 112 30 C138 30 168 42 196 50"
          />
          {CURVATURE_POINTS.map((pt, idx) => {
            const isSelected = idx === selectedPoint;
            return (
              <g
                key={pt.id}
                className="sci-viz__pt"
                onClick={() => setSelectedPoint(idx)}
                onMouseEnter={() => setSelectedPoint(idx)}
              >
                <circle
                  cx={pt.x}
                  cy={pt.y}
                  r={isSelected ? 5.5 : 3.5}
                  fill={isSelected ? "#38bdf8" : "#94a3b8"}
                  stroke={isSelected ? "rgba(56,189,248,0.4)" : "none"}
                  strokeWidth="4"
                />
              </g>
            );
          })}
          <text x="112" y="91" fill="#94a3b8" fontSize="8" textAnchor="middle" fontFamily="monospace">
            Klik / arahkan titik profil κ(s)
          </text>
        </svg>
      </div>
    </div>
  );
}
