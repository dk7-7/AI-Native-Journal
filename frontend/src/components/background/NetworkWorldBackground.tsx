"use client";

import React, { useMemo } from "react";
import { usePathname } from "next/navigation";

export type BackgroundVariant = "hero" | "calm" | "workspace";

export function useBackgroundVariant(): BackgroundVariant | "none" {
  const pathname = usePathname() || "/";

  if (pathname === "/" || pathname === "/login" || pathname === "/register") {
    return "none";
  }

  if (pathname.startsWith("/articles/")) {
    return "calm";
  }

  return "workspace";
}

interface GlobeNode {
  id: number;
  cx: number;
  cy: number;
  r: number;
  mobile: boolean;
  pulseDelay: string;
}

// Deterministic seeded nodes inside a 600x600 globe (center 300,300, radius 275)
const SEEDED_NODES: GlobeNode[] = [
  { id: 0, cx: 185, cy: 95, r: 5, mobile: true, pulseDelay: "0s" },
  { id: 1, cx: 295, cy: 60, r: 7, mobile: true, pulseDelay: "0.8s" },
  { id: 2, cx: 410, cy: 92, r: 6, mobile: true, pulseDelay: "1.6s" },
  { id: 3, cx: 495, cy: 170, r: 7, mobile: true, pulseDelay: "0.4s" },
  { id: 4, cx: 545, cy: 270, r: 5, mobile: true, pulseDelay: "2.1s" },
  { id: 5, cx: 530, cy: 380, r: 6, mobile: true, pulseDelay: "1.2s" },
  { id: 6, cx: 455, cy: 475, r: 5, mobile: true, pulseDelay: "2.5s" },
  { id: 7, cx: 345, cy: 535, r: 7, mobile: false, pulseDelay: "0.9s" },
  { id: 8, cx: 225, cy: 515, r: 5, mobile: false, pulseDelay: "1.9s" },
  { id: 9, cx: 140, cy: 420, r: 6, mobile: true, pulseDelay: "0.3s" },
  { id: 10, cx: 115, cy: 290, r: 5, mobile: true, pulseDelay: "1.4s" },
  { id: 11, cx: 140, cy: 180, r: 6, mobile: true, pulseDelay: "2.2s" },
  { id: 12, cx: 245, cy: 175, r: 5, mobile: true, pulseDelay: "0.6s" },
  { id: 13, cx: 355, cy: 165, r: 7, mobile: true, pulseDelay: "1.7s" },
  { id: 14, cx: 430, cy: 235, r: 5, mobile: true, pulseDelay: "2.8s" },
  { id: 15, cx: 450, cy: 335, r: 7, mobile: true, pulseDelay: "0.5s" },
  { id: 16, cx: 380, cy: 415, r: 5, mobile: true, pulseDelay: "1.5s" },
  { id: 17, cx: 275, cy: 425, r: 6, mobile: false, pulseDelay: "2.4s" },
  { id: 18, cx: 205, cy: 340, r: 5, mobile: true, pulseDelay: "1.1s" },
  { id: 19, cx: 285, cy: 265, r: 7, mobile: true, pulseDelay: "0.2s" },
  { id: 20, cx: 355, cy: 295, r: 5, mobile: false, pulseDelay: "1.8s" },
  { id: 21, cx: 325, cy: 365, r: 6, mobile: false, pulseDelay: "2.6s" },
  { id: 22, cx: 245, cy: 245, r: 4, mobile: false, pulseDelay: "0.7s" },
  { id: 23, cx: 485, cy: 295, r: 4, mobile: false, pulseDelay: "2.0s" },
];

// Triangulated mesh edges (pairs of node IDs)
const GLOBE_EDGES: [number, number][] = [
  [0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 7], [7, 8], [8, 9], [9, 10], [10, 11], [11, 0],
  [0, 12], [1, 12], [1, 13], [2, 13], [3, 13], [3, 14], [4, 14], [4, 23], [5, 23], [5, 15],
  [6, 15], [6, 16], [7, 16], [7, 17], [8, 17], [9, 17], [9, 18], [10, 18], [10, 11], [11, 12],
  [12, 13], [13, 14], [14, 15], [15, 16], [16, 17], [17, 18], [18, 12],
  [12, 19], [13, 19], [14, 20], [19, 20], [15, 20], [15, 21], [16, 21], [17, 21], [18, 21], [19, 21],
  [12, 22], [19, 22], [18, 22], [14, 23], [15, 23], [20, 13],
];

const FLOATING_DOTS = [
  { top: "14%", left: "34%", size: 10, opacity: 0.85, delay: "0s", blur: false },
  { top: "22%", left: "44%", size: 6, opacity: 0.65, delay: "1.1s", blur: false },
  { top: "10%", left: "53%", size: 14, opacity: 0.35, delay: "2.2s", blur: true },
  { top: "28%", left: "38%", size: 8, opacity: 0.55, delay: "0.7s", blur: false },
  { top: "18%", left: "62%", size: 5, opacity: 0.45, delay: "1.8s", blur: false },
  { top: "36%", left: "29%", size: 12, opacity: 0.4, delay: "2.7s", blur: true },
  { top: "48%", left: "36%", size: 6, opacity: 0.75, delay: "0.4s", blur: false },
  { top: "76%", left: "82%", size: 11, opacity: 0.35, delay: "1.5s", blur: true },
  { top: "84%", left: "74%", size: 5, opacity: 0.5, delay: "2.4s", blur: false },
];

interface NetworkWorldBackgroundProps {
  variant?: BackgroundVariant;
}

export function NetworkWorldBackground({
  variant: propVariant,
}: NetworkWorldBackgroundProps) {
  const autoVariant = useBackgroundVariant();
  const variant = propVariant ?? autoVariant;

  const styles = useMemo(() => {
    if (variant === "none") {
      return null;
    }
    if (variant === "calm") {
      return {
        globeOpacity: "opacity-30",
        topGlowOpacity: "opacity-35",
        bottomGlowOpacity: "opacity-25",
        dotsOpacity: "opacity-40",
      };
    }
    if (variant === "workspace") {
      return {
        globeOpacity: "opacity-[0.035]",
        topGlowOpacity: "opacity-[0.04]",
        bottomGlowOpacity: "opacity-[0.04]",
        dotsOpacity: "opacity-[0.04]",
      };
    }
    return {
      globeOpacity: "opacity-100",
      topGlowOpacity: "opacity-90",
      bottomGlowOpacity: "opacity-70",
      dotsOpacity: "opacity-100",
    };
  }, [variant]);

  if (!styles) {
    return null;
  }

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 -z-10 overflow-hidden bg-white"
    >
      {/* Top-center watercolor brown wash */}
      <div
        className={`animate-glow-drift absolute -top-28 left-[16%] h-[420px] w-[680px] rounded-full transition-opacity duration-500 ${styles.topGlowOpacity}`}
        style={{
          background:
            "radial-gradient(ellipse at 35% 40%, color-mix(in srgb, var(--bg-brown) 34%, transparent) 0%, color-mix(in srgb, var(--bg-brown-soft) 24%, transparent) 45%, transparent 75%)",
          filter: "blur(75px)",
        }}
      />

      {/* Bottom-right subtle parchment glow */}
      <div
        className={`animate-glow-drift absolute -bottom-32 -right-24 h-[380px] w-[480px] rounded-full transition-opacity duration-500 ${styles.bottomGlowOpacity}`}
        style={{
          background:
            "radial-gradient(circle at center, color-mix(in srgb, var(--bg-parchment) 50%, transparent) 0%, transparent 70%)",
          filter: "blur(70px)",
          animationDelay: "-12s",
        }}
      />

      {/* Partly cropped triangulated wireframe globe on the left edge */}
      <div
        className={`absolute -left-[28%] -top-[6%] w-[62vw] max-w-[680px] min-w-[300px] sm:-left-[18%] sm:top-[6%] sm:w-[54vw] lg:-left-[12%] lg:top-[8%] transition-opacity duration-500 ${styles.globeOpacity}`}
      >
        <svg
          viewBox="0 0 600 600"
          className="h-auto w-full overflow-visible"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          <defs>
            <clipPath id="globe-clip">
              <circle cx="300" cy="300" r="275" />
            </clipPath>
          </defs>

          {/* Outer curved globe outline arcing on the right edge */}
          <circle
            cx="300"
            cy="300"
            r="275"
            stroke="var(--bg-brown)"
            strokeOpacity="0.45"
            strokeWidth="1.5"
          />
          <circle
            cx="300"
            cy="300"
            r="230"
            stroke="var(--bg-brown-soft)"
            strokeOpacity="0.25"
            strokeWidth="1"
            strokeDasharray="4 6"
          />

          {/* Faint continent silhouettes inside the globe */}
          <g clipPath="url(#globe-clip)" opacity="0.32" fill="var(--bg-parchment)">
            <path d="M110 130 C165 110, 220 135, 235 185 C245 215, 200 245, 215 280 C235 315, 205 355, 165 340 C130 325, 100 250, 110 130 Z" />
            <path d="M290 120 C355 105, 445 125, 480 180 C505 220, 470 275, 420 290 C370 305, 345 260, 315 245 C280 230, 260 150, 290 120 Z" />
            <path d="M315 295 C375 285, 425 325, 415 385 C405 440, 355 475, 325 450 C295 425, 285 335, 315 295 Z" />
            <path d="M445 365 C485 355, 520 385, 505 430 C490 465, 445 455, 435 420 C425 390, 430 370, 445 365 Z" />
          </g>

          {/* Slowly rotating triangulated network mesh */}
          <g
            className="animate-globe-spin"
            style={{ transformOrigin: "300px 300px" }}
          >
            {GLOBE_EDGES.map(([a, b], idx) => {
              const na = SEEDED_NODES[a];
              const nb = SEEDED_NODES[b];
              return (
                <line
                  key={`edge-${idx}`}
                  x1={na.cx}
                  y1={na.cy}
                  x2={nb.cx}
                  y2={nb.cy}
                  stroke="var(--bg-brown)"
                  strokeOpacity="0.65"
                  strokeWidth={idx % 3 === 0 ? 1.4 : 1.0}
                  className={!na.mobile || !nb.mobile ? "hidden sm:block" : ""}
                />
              );
            })}

            {SEEDED_NODES.map((node) => (
              <circle
                key={node.id}
                cx={node.cx}
                cy={node.cy}
                r={node.r}
                fill="var(--bg-brown)"
                fillOpacity={node.id % 4 === 0 ? 0.95 : 0.78}
                className={`${!node.mobile ? "hidden sm:block" : ""} animate-pulse`}
                style={{ animationDelay: node.pulseDelay, animationDuration: "4s" }}
              />
            ))}
          </g>
        </svg>
      </div>

      {/* Scattered floating brown dots & bokeh circles */}
      <div className={`transition-opacity duration-500 ${styles.dotsOpacity}`}>
        {FLOATING_DOTS.map((dot, idx) => (
          <span
            key={idx}
            className="animate-dot-float absolute rounded-full"
            style={{
              top: dot.top,
              left: dot.left,
              width: dot.size,
              height: dot.size,
              opacity: dot.opacity,
              backgroundColor: "var(--bg-brown)",
              filter: dot.blur ? "blur(2px)" : undefined,
              animationDelay: dot.delay,
            }}
          />
        ))}
      </div>
    </div>
  );
}
