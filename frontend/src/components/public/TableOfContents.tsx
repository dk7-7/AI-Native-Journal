"use client";

import React, { useEffect, useState } from "react";

export interface TocHeading {
  id: string;
  text: string;
  level: number;
}

export function TableOfContents({ headings }: { headings: TocHeading[] }) {
  const [activeId, setActiveId] = useState<string>(headings[0]?.id || "");

  useEffect(() => {
    if (headings.length === 0) return;

    const updateActive = () => {
      const scrollBottom = window.innerHeight + window.scrollY;
      const docHeight = document.documentElement.scrollHeight;
      if (docHeight - scrollBottom <= 40) {
        setActiveId(headings[headings.length - 1].id);
        return;
      }

      const offset = 140;
      let current = headings[0].id;
      for (const h of headings) {
        const el = document.getElementById(h.id);
        if (!el) continue;
        if (el.getBoundingClientRect().top <= offset) {
          current = h.id;
        }
      }
      setActiveId(current);
    };

    updateActive();
    window.addEventListener("scroll", updateActive, { passive: true });
    window.addEventListener("resize", updateActive, { passive: true });
    return () => {
      window.removeEventListener("scroll", updateActive);
      window.removeEventListener("resize", updateActive);
    };
  }, [headings]);

  if (headings.length === 0) return null;

  return (
    <nav className="rounded-2xl border border-neutral-200 bg-white p-4 space-y-2 text-neutral-900">
      <div className="text-[11px] font-medium uppercase tracking-wider text-neutral-400 border-b border-neutral-100 pb-2">
        On This Page
      </div>
      <ul className="space-y-1.5 text-xs">
        {headings.map((h) => (
          <li key={h.id} style={{ paddingLeft: h.level === 3 ? "0.75rem" : "0" }}>
            <a
              href={`#${h.id}`}
              onClick={() => setActiveId(h.id)}
              className={`block py-0.5 transition-colors ${
                activeId === h.id
                  ? "font-medium text-brand-600"
                  : "text-neutral-500 hover:text-neutral-900"
              }`}
            >
              {h.text}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}
