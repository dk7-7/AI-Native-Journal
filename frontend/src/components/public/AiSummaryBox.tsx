"use client";

import React, { useState } from "react";
import { ChevronDown, ChevronUp, Globe, Sparkles } from "lucide-react";
import { publicApi } from "@/lib/api-client";

export function AiSummaryBox({
  slug,
  bullets,
}: {
  slug: string;
  bullets: string[];
}) {
  const [open, setOpen] = useState(true);
  const [lang, setLang] = useState("Tamil");
  const [translated, setTranslated] = useState<string[] | null>(null);
  const [translating, setTranslating] = useState(false);

  if (!bullets || bullets.length === 0) return null;

  const handleTranslate = async () => {
    setTranslating(true);
    try {
      const res = await publicApi.translateSummary(slug, lang);
      setTranslated(res.bullets);
    } catch {
      setTranslated(null);
    } finally {
      setTranslating(false);
    }
  };

  const displayBullets = translated || bullets;

  return (
    <div className="rounded-2xl border border-brand-200 bg-brand-50/60 p-5 text-neutral-900">
      <div className="flex items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => setOpen(!open)}
          className="flex items-center gap-2 font-semibold text-sm text-left"
        >
          <Sparkles className="w-4 h-4 text-brand-600" />
          <span>AI summary (TL;DR)</span>
          {open ? (
            <ChevronUp className="w-4 h-4 text-neutral-400" />
          ) : (
            <ChevronDown className="w-4 h-4 text-neutral-400" />
          )}
        </button>

        <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-white border border-brand-200 text-brand-600 font-medium">
          AI summary
        </span>
      </div>

      {open && (
        <div className="mt-3 space-y-3">
          <ul className="list-disc pl-5 space-y-1.5 text-sm text-neutral-700">
            {displayBullets.map((b, i) => (
              <li key={i}>{b}</li>
            ))}
          </ul>

          <div className="pt-3 border-t border-brand-200/60 flex flex-wrap items-center gap-2 text-xs">
            <Globe className="w-3.5 h-3.5 text-brand-600" />
            <select
              value={lang}
              onChange={(e) => setLang(e.target.value)}
              className="px-2.5 py-1 rounded-lg border border-neutral-200 bg-white text-xs text-neutral-700"
            >
              <option value="Tamil">Tamil</option>
              <option value="Spanish">Spanish</option>
              <option value="French">French</option>
              <option value="German">German</option>
              <option value="Hindi">Hindi</option>
              <option value="Japanese">Japanese</option>
            </select>
            <button
              type="button"
              onClick={handleTranslate}
              disabled={translating}
              className="px-3 py-1 rounded-lg border border-brand-200 bg-white hover:bg-brand-50 text-brand-600 font-medium text-xs transition"
            >
              {translating ? "Translating..." : "Summarize in my language"}
            </button>
            {translated && (
              <button
                type="button"
                onClick={() => setTranslated(null)}
                className="text-xs text-neutral-500 hover:text-neutral-800 underline"
              >
                Reset
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
