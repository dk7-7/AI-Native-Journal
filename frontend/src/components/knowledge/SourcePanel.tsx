"use client";

import React, { useEffect, useRef } from "react";
import { X, FileText, Bookmark } from "lucide-react";
import type { KnowledgeSource } from "@/types";
import { ScrollFade } from "@/components/ui/ScrollFade";

interface SourcePanelProps {
  source: KnowledgeSource | null;
  onClose: () => void;
}

export function SourcePanel({ source, onClose }: SourcePanelProps) {
  const closeBtnRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!source) return;
    closeBtnRef.current?.focus();
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [source, onClose]);

  if (!source) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="source-panel-title"
      className="fixed inset-0 z-50 flex justify-end bg-neutral-900/30 backdrop-blur-xs"
      onClick={onClose}
    >
      <div
        className="flex h-full w-full max-w-md flex-col border-l border-neutral-200 bg-white p-6 shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between border-b border-neutral-100 pb-4">
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-brand-200 bg-brand-50 text-xs font-semibold text-brand-600">
              [{source.chunk_number}]
            </span>
            <div>
              <h3 id="source-panel-title" className="text-sm font-semibold text-neutral-900">
                Source Passage
              </h3>
              <p className="text-xs text-neutral-500">
                Match confidence: {(source.score * 100).toFixed(0)}%
              </p>
            </div>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            onClick={onClose}
            aria-label="Close source panel"
            className="flex h-9 w-9 items-center justify-center rounded-lg text-neutral-400 hover:bg-neutral-100 hover:text-neutral-600"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <ScrollFade
          ariaLabel="Source passage"
          containerClassName="mt-5 flex-1"
          className="space-y-4 py-1"
        >
          <div className="rounded-xl border border-neutral-200 bg-neutral-50/70 p-4 space-y-2">
            <div className="flex items-center gap-2 text-xs font-medium text-neutral-700">
              <FileText className="h-4 w-4 text-brand-600" />
              <span>{source.title}</span>
            </div>
            <div className="flex items-center gap-2 text-xs text-neutral-500">
              <Bookmark className="h-3.5 w-3.5 text-neutral-400" />
              <span>Page {source.page}</span>
            </div>
          </div>

          <div className="space-y-2">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-neutral-400">
              Cited Excerpt
            </h4>
            <blockquote className="rounded-xl border border-brand-200 bg-brand-50/40 p-4 text-sm leading-relaxed text-neutral-800">
              {source.snippet}
            </blockquote>
          </div>
        </ScrollFade>
      </div>
    </div>
  );
}
