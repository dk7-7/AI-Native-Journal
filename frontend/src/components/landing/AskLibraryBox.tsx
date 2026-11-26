"use client";

import React, { useState } from "react";
import Link from "next/link";
import { AlertCircle, BookOpen, Loader2, Send, Sparkles } from "lucide-react";
import { publicApi } from "@/lib/api-client";
import type { PublicAskResponse } from "@/types/public";

const SUGGESTED_QUESTIONS = [
  "How does human editorial review work?",
  "What topics are covered in the library?",
  "How are AI drafts verified before publishing?",
];

export function AskLibraryBox() {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<PublicAskResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function submitQuestion(qText: string) {
    const trimmed = qText.trim();
    if (!trimmed || loading) return;
    setLoading(true);
    setError(null);
    try {
      const res = await publicApi.askLibrary(trimmed);
      setResult(res);
    } catch {
      setError("Service is temporarily busy or rate-limited. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    submitQuestion(question);
  }

  return (
    <section
      aria-labelledby="ask-library-heading"
      className="animate-reveal rounded-xl border border-brand-200 bg-brand-50/50 p-6 shadow-xs sm:p-8 space-y-5"
    >
      <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-center">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-1.5 text-xs font-medium text-brand-700">
            <Sparkles className="h-3.5 w-3.5 text-brand-600" />
            AI-Assisted Library Q&amp;A
          </div>
          <h2
            id="ask-library-heading"
            className="text-xl font-semibold tracking-tight text-neutral-900"
          >
            Ask the Library
          </h2>
        </div>
        <span className="self-start rounded-full border border-brand-200 bg-white px-3 py-1 text-[11px] font-medium text-brand-700">
          AI-Generated · Cited Sources
        </span>
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-3 sm:flex-row">
        <input
          type="text"
          aria-label="Ask a question about published articles"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask anything grounded in our published articles..."
          className="flex-1 rounded-xl border border-neutral-200 bg-white px-4 py-2.5 text-sm text-neutral-900 placeholder:text-neutral-400 transition focus:border-brand-600 focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading || !question.trim()}
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-brand-600 px-5 py-2.5 text-sm font-medium text-white shadow-xs transition hover:bg-brand-700 disabled:opacity-50"
        >
          {loading ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Send className="h-4 w-4" />
          )}
          Ask Library
        </button>
      </form>

      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs text-neutral-500">Try asking:</span>
        {SUGGESTED_QUESTIONS.map((q) => (
          <button
            key={q}
            type="button"
            onClick={() => {
              setQuestion(q);
              submitQuestion(q);
            }}
            className="rounded-full border border-brand-200/80 bg-white px-3 py-1 text-xs font-medium text-neutral-700 transition hover:border-brand-400 hover:text-brand-700"
          >
            {q}
          </button>
        ))}
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700"
        >
          <span>{error}</span>
          <button
            type="button"
            onClick={() => submitQuestion(question)}
            className="font-semibold underline"
          >
            Retry
          </button>
        </div>
      )}

      {result && (
        <div className="space-y-4 rounded-xl border border-neutral-200 bg-white p-5 shadow-xs">
          {!result.sufficient_context && (
            <div className="flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs font-medium text-amber-800">
              <AlertCircle className="h-4 w-4 shrink-0 text-amber-600" />
              <span>
                Not enough information in our published library to answer this
                question reliably.
              </span>
            </div>
          )}

          <p className="text-sm leading-relaxed text-neutral-800">
            {result.answer}
          </p>

          {result.sources && result.sources.length > 0 && (
            <div className="space-y-2 border-t border-neutral-100 pt-3">
              <span className="text-xs font-medium text-neutral-500">
                Sources
              </span>
              <div className="flex flex-wrap gap-2">
                {result.sources.map((src, idx) => (
                  <Link
                    key={`${src.slug}-${idx}`}
                    href={`/articles/${src.slug}`}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-brand-200 bg-brand-50 px-3 py-1.5 text-xs font-medium text-brand-700 transition hover:bg-brand-100"
                  >
                    <BookOpen className="h-3.5 w-3.5 text-brand-600" />
                    <span>[{idx + 1}]</span>
                    <span className="max-w-[200px] truncate">{src.title}</span>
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
