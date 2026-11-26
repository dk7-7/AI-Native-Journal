"use client";

import React, { useEffect, useRef } from "react";

export function ReadingProgress() {
  const barRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // Use native CSS scroll-driven animation when supported; fallback only for unsupported browsers
    if (
      typeof CSS !== "undefined" &&
      CSS.supports("animation-timeline", "scroll()")
    ) {
      return;
    }
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;
    }

    const onScroll = () => {
      const bar = barRef.current;
      if (!bar) return;
      const total =
        document.documentElement.scrollHeight - window.innerHeight;
      const ratio =
        total <= 0 ? 0 : Math.min(1, Math.max(0, window.scrollY / total));
      bar.style.transform = `scaleX(${ratio})`;
    };

    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <div
      aria-hidden="true"
      className="fixed top-0 left-0 right-0 z-50 h-1 bg-brand-100"
    >
      <div
        ref={barRef}
        className="reading-progress-bar h-full w-full origin-left bg-brand-600"
        style={{ transform: "scaleX(0)" }}
      />
    </div>
  );
}
