"use client";

import React, { useState } from "react";
import Link from "next/link";
import { BookOpen } from "lucide-react";
import type { ChatCitation } from "@/hooks/useChat";

interface CitationChipsProps {
  citations: ChatCitation[];
  sufficientContext?: boolean;
  intent?: string;
}

export const CitationChips = React.memo(function CitationChips({
  citations,
  sufficientContext = true,
  intent,
}: CitationChipsProps) {
  const [expandedExcerpt, setExpandedExcerpt] = useState<ChatCitation | null>(null);

  if (!sufficientContext || citations.length === 0) {
    return null;
  }

  const isProductHelp = intent === "product_help";

  return (
    <div className="max-w-[85%] space-y-1.5 pl-0.5">
      <div className="text-[11px] font-medium text-neutral-500">
        {isProductHelp ? "Guide topics" : "Sources"}
      </div>
      <div className="flex flex-wrap gap-1.5">
        {citations.map((cit, idx) =>
          isProductHelp ? (
            <span
              key={`${cit.title}-${idx}`}
              title={cit.title}
              className="inline-flex max-w-[200px] items-center gap-1.5 rounded-full border border-brand-200 bg-brand-50 px-2.5 py-1 text-[11px] font-medium text-brand-700"
            >
              <BookOpen className="h-3 w-3 shrink-0" />
              <span className="truncate">{cit.title}</span>
            </span>
          ) : cit.slug ? (
            <Link
              key={`${cit.slug}-${idx}`}
              href={`/articles/${cit.slug}`}
              title={cit.title}
              className="inline-flex max-w-[200px] items-center gap-1.5 rounded-full border border-brand-200 bg-brand-50 px-2.5 py-1 text-[11px] font-medium text-brand-700 transition hover:border-brand-300 hover:bg-brand-100"
            >
              <BookOpen className="h-3 w-3 shrink-0" />
              <span className="truncate">{cit.title}</span>
            </Link>
          ) : (
            <button
              key={`${cit.title}-${idx}`}
              type="button"
              title={cit.title}
              onClick={() =>
                setExpandedExcerpt((prev) =>
                  prev?.title === cit.title && prev?.excerpt === cit.excerpt
                    ? null
                    : cit
                )
              }
              className="inline-flex max-w-[200px] items-center gap-1.5 rounded-full border border-brand-200 bg-brand-50 px-2.5 py-1 text-[11px] font-medium text-brand-700 transition hover:border-brand-300 hover:bg-brand-100"
            >
              <BookOpen className="h-3 w-3 shrink-0" />
              <span className="truncate">
                {cit.title}
                {cit.pageNumber ? ` (p.${cit.pageNumber})` : ""}
              </span>
            </button>
          )
        )}
      </div>

      {expandedExcerpt && (
        <div className="rounded-xl border border-brand-200 bg-brand-50/70 p-2.5 text-xs text-neutral-700">
          <div className="mb-1 flex items-center justify-between gap-2 font-semibold text-brand-800">
            <span className="truncate">{expandedExcerpt.title}</span>
            <button
              type="button"
              onClick={() => setExpandedExcerpt(null)}
              className="text-[11px] font-medium text-brand-600 hover:underline"
            >
              Close
            </button>
          </div>
          <p className="leading-relaxed text-neutral-600">{expandedExcerpt.excerpt}</p>
        </div>
      )}
    </div>
  );
});
