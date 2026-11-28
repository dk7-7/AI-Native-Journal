"use client";

import React, { useState } from "react";
import { Loader2, MessageSquare, Send } from "lucide-react";
import { publicApi } from "@/lib/api-client";
import { RagAnswerView } from "@/components/rag/RagAnswerView";
import type { PublicAskResponse } from "@/types/public";

export function AskArticlePanel({ slug }: { slug: string }) {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [res, setRes] = useState<PublicAskResponse | null>(null);

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim()) return;
    setLoading(true);
    try {
      const data = await publicApi.askArticle(slug, question.trim());
      setRes(data);
    } catch {
      setRes({
        answer: "Unable to answer right now. Please try again.",
        sufficient_context: false,
        ai_generated: true,
        sources: [],
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="rounded-2xl border border-neutral-200 bg-neutral-50/70 p-4 space-y-3 text-neutral-900">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold flex items-center gap-1.5">
          <MessageSquare className="w-3.5 h-3.5 text-brand-600" />
          Ask about this article
        </span>
        <span className="text-[10px] text-neutral-400">Scoped RAG</span>
      </div>

      <form onSubmit={handleAsk} className="flex gap-1.5">
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask a question..."
          className="flex-1 min-w-0 px-3 py-1.5 rounded-xl border border-neutral-200 bg-white text-xs focus:outline-none focus:border-brand-600"
        />
        <button
          type="submit"
          disabled={loading || !question.trim()}
          className="px-3 py-1.5 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-xs font-medium disabled:opacity-50 transition"
          aria-label="Ask about this article"
        >
          {loading ? (
            <Loader2 className="w-3.5 h-3.5 animate-spin" />
          ) : (
            <Send className="w-3.5 h-3.5" />
          )}
        </button>
      </form>

      {res && (
        <div className="rounded-xl bg-white border border-neutral-200 p-3 space-y-2 text-xs">
          <div className="text-[10px] font-medium text-brand-600">
            AI-Generated Answer
          </div>
          <RagAnswerView answer={res.answer} className="leading-relaxed text-neutral-700" />
          {res.sources[0]?.excerpt && (
            <div className="pt-2 border-t border-neutral-100 text-[11px] text-neutral-500 italic">
              Cited passage: &ldquo;{res.sources[0].excerpt}&rdquo;
            </div>
          )}
        </div>
      )}
    </div>
  );
}
