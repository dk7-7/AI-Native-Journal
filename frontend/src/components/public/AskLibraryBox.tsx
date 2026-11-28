"use client";

import React, { useState } from "react";
import Link from "next/link";
import { BookOpen, Loader2, Send, Sparkles } from "lucide-react";
import { publicApi } from "@/lib/api-client";
import { RagAnswerView } from "@/components/rag/RagAnswerView";
import type { PublicAskResponse } from "@/types/public";

export function AskLibraryBox() {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<PublicAskResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await publicApi.askLibrary(question.trim());
      setResult(res);
    } catch {
      setError("Rate limit reached or service unavailable. Please try again shortly.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="rounded-2xl border border-brand-200 bg-brand-50/60 p-6 sm:p-8 space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-1.5 text-xs font-medium text-brand-600">
            <Sparkles className="w-3.5 h-3.5" /> Ask the Library
          </div>
          <h2 className="text-xl font-semibold text-neutral-900">
            Ask anything about our articles
          </h2>
        </div>
        <span className="text-[11px] px-2.5 py-1 rounded-full bg-white border border-brand-200 text-brand-600 font-medium self-start">
          AI-Generated &bull; Cited Sources
        </span>
      </div>

      <form onSubmit={handleAsk} className="flex flex-col sm:flex-row gap-3">
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="e.g. How do plants get energy? or How does approval prevent AI mistakes?"
          className="flex-1 px-4 py-2.5 rounded-xl bg-white text-neutral-900 border border-neutral-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-600/20 focus:border-brand-600 transition"
        />
        <button
          type="submit"
          disabled={loading || !question.trim()}
          className="px-5 py-2.5 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-sm font-medium flex items-center justify-center gap-2 disabled:opacity-50 transition"
        >
          {loading ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <Send className="w-4 h-4" />
          )}
          Ask Library
        </button>
      </form>

      {error && (
        <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs">
          {error}
        </div>
      )}

      {result && (
        <div className="rounded-xl bg-white border border-neutral-200 p-5 space-y-4">
          <div className="flex items-center justify-between text-xs border-b border-neutral-100 pb-2.5">
            <span className="font-medium text-brand-600">AI-Generated Answer</span>
            <span className="text-neutral-400">
              {result.sufficient_context
                ? "Grounded in published articles"
                : "Insufficient context"}
            </span>
          </div>
          <p className="text-sm text-neutral-700 leading-relaxed">{result.answer}</p>

          {result.sources.length > 0 && (
            <div className="pt-3 border-t border-neutral-100 space-y-2.5">
              <div className="text-xs font-medium text-neutral-400">
                Source Articles
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {result.sources.map((src) => (
                  <Link
                    key={src.slug}
                    href={`/articles/${src.slug}`}
                    className="p-3 rounded-xl border border-neutral-200 bg-neutral-50/70 hover:border-brand-300 hover:bg-brand-50/40 transition block"
                  >
                    <div className="font-medium text-xs flex items-center gap-1.5 text-neutral-900">
                      <BookOpen className="w-3.5 h-3.5 text-brand-600 shrink-0" />
                      <span className="truncate">{src.title}</span>
                    </div>
                    <p className="text-[11px] text-neutral-500 mt-1 line-clamp-2 italic">
                      &ldquo;{src.excerpt}&rdquo;
                    </p>
                  </Link>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
