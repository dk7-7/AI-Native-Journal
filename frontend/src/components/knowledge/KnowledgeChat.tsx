"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  Send,
  Sparkles,
  AlertCircle,
  ThumbsUp,
  ThumbsDown,
  BookOpen,
  Loader2,
  RotateCcw,
  ArrowDown,
} from "lucide-react";
import { agentsApi, knowledgeApi } from "@/lib/api-client";
import type { KnowledgeDocument, KnowledgeSource } from "@/types";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  qa_id?: string;
  sufficient_context?: boolean;
  sources?: KnowledgeSource[];
  feedback?: 1 | -1 | null;
  isError?: boolean;
}

interface KnowledgeChatProps {
  selectedDocuments: KnowledgeDocument[];
  onSelectSource: (source: KnowledgeSource) => void;
}

export function KnowledgeChat({
  selectedDocuments,
  onSelectSource,
}: KnowledgeChatProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [feedbackError, setFeedbackError] = useState<string | null>(null);
  const [isScrolledUp, setIsScrolledUp] = useState(false);
  const [budgetInfo, setBudgetInfo] = useState<{ remaining_tokens: number; daily_limit: number } | null>(null);
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let active = true;
    agentsApi
      .budget()
      .then((b) => {
        if (active) setBudgetInfo(b);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [messages.length]);

  const scrollToLatest = useCallback((behavior: ScrollBehavior = "smooth") => {
    messagesEndRef.current?.scrollIntoView({ behavior });
  }, []);

  useEffect(() => {
    if (!isScrolledUp) {
      scrollToLatest("smooth");
    }
  }, [messages, loading, isScrolledUp, scrollToLatest]);

  const handleScroll = () => {
    const el = scrollContainerRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    setIsScrolledUp(distanceFromBottom > 80);
  };

  async function sendQuestion(q: string) {
    if (!q || loading) return;

    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      content: q,
    };

    const historyPayload = messages
      .filter((m) => !m.isError)
      .slice(-6)
      .map((m) => ({
        role: m.role,
        content: m.content,
      }));

    setMessages((prev) => [...prev, userMsg]);
    setLoading(true);
    setFeedbackError(null);

    try {
      const payload = {
        question: q,
        document_ids:
          selectedDocuments.length > 0
            ? selectedDocuments.map((d) => d.id)
            : undefined,
        history: historyPayload,
      };
      const streamId = `a-${Date.now()}`;
      let streamedText = "";
      let metaRes: Awaited<ReturnType<typeof knowledgeApi.ask>> | null = null;

      setInput("");
      try {
        await knowledgeApi.askStream(payload, {
          onToken: (tok) => {
            streamedText += tok;
            setMessages((prev) => {
              const exists = prev.some((m) => m.id === streamId);
              if (!exists) {
                return [
                  ...prev,
                  { id: streamId, role: "assistant", content: streamedText },
                ];
              }
              return prev.map((m) =>
                m.id === streamId ? { ...m, content: streamedText } : m
              );
            });
          },
          onMeta: (meta) => {
            metaRes = meta;
          },
        });
      } catch {
        metaRes = await knowledgeApi.ask(payload);
        streamedText = metaRes.answer;
      }

      const finalRes = metaRes;
      setMessages((prev) => {
        const exists = prev.some((m) => m.id === streamId);
        const msg: ChatMessage = {
          id: streamId,
          role: "assistant",
          content: streamedText || finalRes?.answer || "",
          qa_id: finalRes?.qa_id,
          sufficient_context: finalRes?.sufficient_context,
          sources: finalRes?.sources || [],
          feedback: null,
        };
        if (exists) {
          return prev.map((m) => (m.id === streamId ? msg : m));
        }
        return [...prev, msg];
      });
    } catch {
      setInput(q);
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: "assistant",
          content: "Unable to query the knowledge base right now. Please try again.",
          sufficient_context: false,
          sources: [],
          isError: true,
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function handleSend(e: React.FormEvent) {
    e.preventDefault();
    sendQuestion(input.trim());
  }

  async function handleFeedback(msgId: string, qaId: string, val: 1 | -1) {
    setFeedbackError(null);
    try {
      await knowledgeApi.feedback(qaId, val);
      setMessages((prev) =>
        prev.map((m) => (m.id === msgId ? { ...m, feedback: val } : m))
      );
    } catch {
      setFeedbackError("Could not save feedback. Please try again.");
    }
  }

  return (
    <div className="flex h-[680px] flex-col rounded-2xl border border-neutral-200 bg-white overflow-hidden">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-neutral-100 px-5 py-4">
        <div className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-xl border border-brand-200 bg-brand-50 text-brand-600">
            <Sparkles className="h-4 w-4" />
          </span>
          <div>
            <h2 className="text-sm font-semibold text-neutral-900">
              Content Knowledge Assistant
            </h2>
            <p className="text-xs text-neutral-500">
              Grounded answers with page-level citations and refusal on missing context.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span className="rounded-full border border-neutral-200 bg-neutral-50 px-3 py-1 text-[11px] font-medium text-neutral-600">
            {selectedDocuments.length > 0
              ? `Scoped to ${selectedDocuments.length} doc${selectedDocuments.length > 1 ? "s" : ""}`
              : "Searching all accessible docs"}
          </span>
          {messages.length > 0 && (
            <button
              type="button"
              onClick={() => {
                setMessages([]);
                setFeedbackError(null);
              }}
              className="inline-flex items-center gap-1 rounded-xl border border-neutral-200 bg-white px-2.5 py-1 text-[11px] font-medium text-neutral-600 hover:border-brand-300 hover:text-brand-600"
            >
              <RotateCcw className="h-3 w-3" />
              Clear
            </button>
          )}
        </div>
      </div>

      {/* Messages */}
      <div className="relative flex-1 min-h-0 overflow-hidden bg-neutral-50/40">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 top-0 z-10 h-4 bg-gradient-to-b from-white to-transparent"
        />
        <div
          ref={scrollContainerRef}
          onScroll={handleScroll}
          tabIndex={0}
          role="region"
          aria-label="Chat messages"
          className="scroll-hidden overscroll-contain h-full space-y-4 overflow-y-auto p-5"
        >
        {messages.length === 0 && (
          <div className="flex h-full flex-col items-center justify-center text-center px-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-brand-200 bg-brand-50 text-brand-600">
              <BookOpen className="h-6 w-6" />
            </div>
            <h3 className="mt-4 text-sm font-semibold text-neutral-900">
              Ask a question about your documents
            </h3>
            <p className="mt-1 max-w-sm text-xs leading-relaxed text-neutral-500">
              Every answer is generated strictly from retrieved passages. Click any
              numbered citation chip to inspect the exact source page and excerpt.
            </p>
          </div>
        )}

        {messages.map((msg) =>
          msg.role === "user" ? (
            <div key={msg.id} className="flex justify-end">
              <div className="max-w-[80%] rounded-2xl rounded-tr-sm bg-brand-600 px-4 py-2.5 text-sm text-white shadow-xs">
                {msg.content}
              </div>
            </div>
          ) : (
            <div key={msg.id} className="flex justify-start">
              <div className="max-w-[88%] space-y-3 rounded-2xl rounded-tl-sm border border-neutral-200 bg-white p-4 shadow-xs">
                {msg.sufficient_context === false && !msg.isError && (
                  <div className="flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-medium text-amber-800">
                    <AlertCircle className="h-4 w-4 shrink-0 text-amber-600" />
                    <span>Not enough information in your documents</span>
                  </div>
                )}

                {msg.isError && (
                  <div className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-700">
                    <AlertCircle className="h-4 w-4 shrink-0" />
                    <span>Request failed — your question is still in the input box below.</span>
                  </div>
                )}

                <p className="whitespace-pre-wrap text-sm leading-relaxed text-neutral-800">
                  {msg.content}
                </p>

                {msg.sources && msg.sources.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5 border-t border-neutral-100 pt-3">
                    <span className="mr-1 text-[11px] font-medium text-neutral-400">
                      Sources:
                    </span>
                    {msg.sources.map((src) => (
                      <button
                        key={`${src.chunk_id}-${src.chunk_number}`}
                        type="button"
                        onClick={() => onSelectSource(src)}
                        className="inline-flex items-center gap-1 rounded-lg border border-brand-200 bg-brand-50 px-2.5 py-1 text-[11px] font-medium text-brand-700 transition hover:bg-brand-100"
                      >
                        <span>[{src.chunk_number}]</span>
                        <span className="max-w-[140px] truncate">{src.title}</span>
                        <span className="text-brand-600">p.{src.page}</span>
                      </button>
                    ))}
                  </div>
                )}

                {msg.qa_id && (
                  <div className="flex items-center justify-end gap-1.5 pt-1">
                    <button
                      type="button"
                      onClick={() => handleFeedback(msg.id, msg.qa_id!, 1)}
                      aria-label="Helpful"
                      aria-pressed={msg.feedback === 1}
                      className={`rounded-lg p-1.5 transition ${
                        msg.feedback === 1
                          ? "bg-emerald-50 text-emerald-600"
                          : "text-neutral-400 hover:bg-neutral-100 hover:text-neutral-600"
                      }`}
                    >
                      <ThumbsUp className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleFeedback(msg.id, msg.qa_id!, -1)}
                      aria-label="Not helpful"
                      aria-pressed={msg.feedback === -1}
                      className={`rounded-lg p-1.5 transition ${
                        msg.feedback === -1
                          ? "bg-red-50 text-red-600"
                          : "text-neutral-400 hover:bg-neutral-100 hover:text-neutral-600"
                      }`}
                    >
                      <ThumbsDown className="h-3.5 w-3.5" />
                    </button>
                  </div>
                )}
              </div>
            </div>
          )
        )}

        {loading && (
          <div className="flex justify-start">
            <div className="inline-flex items-center gap-2 rounded-2xl border border-neutral-200 bg-white px-4 py-3 text-xs text-neutral-500">
              <Loader2 className="h-4 w-4 animate-spin text-brand-600" />
              Retrieving passages and verifying citations...
            </div>
          </div>
        )}
          <div ref={messagesEndRef} />
        </div>
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 bottom-0 z-10 h-4 bg-gradient-to-t from-white to-transparent"
        />
        {isScrolledUp && messages.length > 0 && (
          <button
            type="button"
            onClick={() => {
              setIsScrolledUp(false);
              scrollToLatest("smooth");
            }}
            className="absolute bottom-3 left-1/2 z-20 flex -translate-x-1/2 items-center gap-1 rounded-full border border-neutral-200 bg-white px-3 py-1 text-[11px] font-medium text-neutral-700 shadow-md transition hover:bg-brand-50 hover:text-brand-700"
          >
            <ArrowDown className="h-3 w-3" />
            Scroll to latest
          </button>
        )}
      </div>

      {feedbackError && (
        <div className="border-t border-red-200 bg-red-50 px-4 py-2 text-xs text-red-700">
          {feedbackError}
        </div>
      )}

      {budgetInfo && (
        <div className="flex items-center justify-end border-t border-neutral-100 bg-neutral-50/70 px-4 py-1 text-[11px] text-neutral-500">
          <span>
            {budgetInfo.remaining_tokens.toLocaleString()} / {budgetInfo.daily_limit.toLocaleString()} AI tokens left today
          </span>
        </div>
      )}

      {/* Input */}
      <form
        onSubmit={handleSend}
        className="flex items-center gap-2 border-t border-neutral-200 bg-white p-4"
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask a question from your uploaded knowledge base..."
          aria-label="Ask a question"
          className="flex-1 rounded-xl border border-neutral-200 bg-white px-4 py-2.5 text-sm text-neutral-900 placeholder:text-neutral-400 focus:border-brand-600 focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          className="inline-flex items-center gap-1.5 rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-medium text-white shadow-xs transition hover:bg-brand-700 disabled:opacity-50"
        >
          <Send className="h-4 w-4" />
          Ask
        </button>
      </form>
    </div>
  );
}
