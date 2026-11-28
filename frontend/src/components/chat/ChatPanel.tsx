"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowDown,
  Minus,
  RotateCcw,
  Sparkles,
  WifiOff,
  RefreshCw,
} from "lucide-react";
import { BrandLogo } from "@/components/ui/BrandLogo";
import { ChatMessage, TypingIndicator } from "@/components/chat/ChatMessage";
import { ChatInput } from "@/components/chat/ChatInput";
import type { ChatMessageItem } from "@/hooks/useChat";

const SUGGESTION_CHIPS = [
  "How does publishing work?",
  "What can I do as an author?",
  "How do I ask the library a question?",
  "What's new in the library?",
  "Take a quick tour",
];

interface ChatPanelProps {
  messages: ChatMessageItem[];
  isLoading: boolean;
  error: string | null;
  isOffline: boolean;
  articleSlug: string | null;
  articleTitle: string | null;
  scopeToArticle: boolean;
  onToggleScope: () => void;
  onSend: (text: string) => void;
  onRetry: () => void;
  onClear: () => void;
  onClose: () => void;
  onFeedback: (messageId: string, feedback: 1 | -1) => void;
}

export default function ChatPanel({
  messages,
  isLoading,
  error,
  isOffline,
  articleSlug,
  articleTitle,
  scopeToArticle,
  onToggleScope,
  onSend,
  onRetry,
  onClear,
  onClose,
  onFeedback,
}: ChatPanelProps) {
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const [isScrolledUp, setIsScrolledUp] = useState(false);
  const [focusTrigger, setFocusTrigger] = useState(0);

  const scrollToLatest = useCallback((behavior: ScrollBehavior = "smooth") => {
    messagesEndRef.current?.scrollIntoView({ behavior });
  }, []);

  useEffect(() => {
    if (!isScrolledUp) {
      scrollToLatest("smooth");
    }
  }, [messages, isLoading, isScrolledUp, scrollToLatest]);

  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        onClose();
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  const handleScroll = () => {
    const el = scrollContainerRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    setIsScrolledUp(distanceFromBottom > 120);
  };

  const handleSendAndFocus = useCallback(
    (text: string) => {
      setIsScrolledUp(false);
      onSend(text);
      setFocusTrigger((n) => n + 1);
    },
    [onSend]
  );

  const displayTitle =
    articleTitle || (articleSlug ? articleSlug.replace(/-/g, " ") : "");
  const headerSubtitle =
    articleSlug && scopeToArticle
      ? `Chatting about: ${displayTitle}`
      : "Grounded in published articles";

  return (
    <section
      role="dialog"
      aria-label="Library Assistant"
      className="animate-reveal fixed inset-x-3 bottom-20 z-40 flex h-[85vh] max-h-[600px] flex-col overflow-hidden rounded-2xl border border-neutral-200 bg-white shadow-2xl sm:inset-x-auto sm:bottom-24 sm:right-6 sm:h-[560px] sm:w-[380px]"
    >
      {/* Header */}
      <header className="flex shrink-0 items-center justify-between border-b border-neutral-200 bg-white px-4 py-3">
        <div className="flex min-w-0 items-center gap-2.5">
          <BrandLogo className="h-8 w-8" />
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-semibold text-neutral-900">
                Library Assistant
              </h2>
              <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-emerald-50 px-1.5 py-0.5 text-[10px] font-medium text-emerald-700">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                Online
              </span>
            </div>
            <p className="truncate text-[11px] text-neutral-500" title={headerSubtitle}>
              {headerSubtitle}
            </p>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-1">
          {messages.length > 0 && (
            <button
              type="button"
              onClick={onClear}
              title="New chat"
              aria-label="New chat"
              className="rounded-lg p-1.5 text-neutral-500 transition hover:bg-brand-50 hover:text-brand-700"
            >
              <RotateCcw className="h-4 w-4" />
            </button>
          )}
          <button
            type="button"
            onClick={onClose}
            title="Minimize chat"
            aria-label="Minimize chat"
            className="rounded-lg p-1.5 text-neutral-500 transition hover:bg-neutral-100 hover:text-neutral-800"
          >
            <Minus className="h-4 w-4" />
          </button>
        </div>
      </header>

      {/* Article scope toggle bar on /articles/[slug] */}
      {articleSlug && (
        <div className="flex shrink-0 items-center justify-between gap-2 border-b border-brand-100 bg-brand-50/80 px-4 py-2 text-xs">
          <span className="truncate font-medium text-brand-800">
            {scopeToArticle
              ? `Scoped to: ${displayTitle}`
              : "Scope: All published articles"}
          </span>
          <button
            type="button"
            onClick={onToggleScope}
            className="shrink-0 rounded-full border border-brand-200 bg-white px-2.5 py-0.5 text-[11px] font-medium text-brand-700 transition hover:bg-brand-100"
          >
            {scopeToArticle ? "All articles" : "This article"}
          </button>
        </div>
      )}

      {/* Offline banner */}
      {isOffline && (
        <div className="flex shrink-0 items-center gap-2 border-b border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-800">
          <WifiOff className="h-3.5 w-3.5 shrink-0" />
          <span>You are offline. Reconnect to send messages.</span>
        </div>
      )}

      {/* Messages area */}
      <div className="relative flex-1 overflow-hidden">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 top-0 z-10 h-4 bg-gradient-to-b from-white to-transparent"
        />
        <div
          ref={scrollContainerRef}
          onScroll={handleScroll}
          tabIndex={0}
          role="log"
          aria-live="polite"
          aria-label="Chat messages"
          className="h-full overflow-y-auto overscroll-contain px-4 pt-4 pb-14"
        >
          {messages.length === 0 ? (
            <div className="flex h-full flex-col justify-center space-y-4 text-center">
              <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-2xl border border-brand-200 bg-brand-50 text-brand-600">
                <Sparkles className="h-5 w-5" />
              </div>
              <div className="space-y-1">
                <p className="text-sm font-medium text-neutral-900">
                  Hi! Ask me anything about the articles in this library.
                </p>
                <p className="text-xs text-neutral-500">
                  Answers include clickable citations to published sources.
                </p>
              </div>
              <div className="flex flex-wrap justify-center gap-2 pt-1">
                {SUGGESTION_CHIPS.map((chip) => (
                  <button
                    key={chip}
                    type="button"
                    onClick={() => handleSendAndFocus(chip)}
                    className="rounded-xl border border-neutral-200 bg-white px-3 py-1.5 text-xs font-medium text-neutral-700 transition hover:border-brand-300 hover:bg-brand-50 hover:text-brand-800"
                  >
                    {chip}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="flex flex-col">
              {messages.map((msg, index) => {
                const prev = index > 0 ? messages[index - 1] : null;
                const isConsecutive = Boolean(prev && prev.role === msg.role);
                return (
                  <ChatMessage
                    key={msg.id}
                    message={msg}
                    isConsecutive={isConsecutive}
                    onFeedback={onFeedback}
                    onSelectSuggestion={handleSendAndFocus}
                  />
                );
              })}
            </div>
          )}

          {isLoading && (
            <div className="mt-3">
              <TypingIndicator />
            </div>
          )}

          {error && (
            <div className="animate-chat-message mt-3 flex items-center justify-between gap-2 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
              <span>{error}</span>
              <button
                type="button"
                onClick={onRetry}
                className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-white px-2 py-1 font-medium text-red-700 shadow-2xs transition hover:bg-red-100"
              >
                <RefreshCw className="h-3 w-3" />
                Retry
              </button>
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
            className="absolute bottom-3 left-1/2 z-10 flex -translate-x-1/2 items-center gap-1 rounded-full border border-neutral-200 bg-white px-3 py-1 text-[11px] font-medium text-neutral-700 shadow-md transition hover:bg-brand-50 hover:text-brand-700"
          >
            <ArrowDown className="h-3 w-3" />
            Scroll to latest
          </button>
        )}
      </div>

      {/* Input bar */}
      <ChatInput
        isLoading={isLoading}
        isOffline={isOffline}
        onSend={handleSendAndFocus}
        focusTrigger={focusTrigger}
      />
    </section>
  );
}
