"use client";

import React, { useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import { usePathname } from "next/navigation";
import { MessageCircle, X } from "lucide-react";
import { useChat } from "@/hooks/useChat";

function ChatPanelSkeleton() {
  return (
    <div
      aria-label="Loading Library Assistant"
      className="fixed inset-x-3 bottom-20 z-40 flex h-[85vh] max-h-[600px] flex-col overflow-hidden rounded-2xl border border-neutral-200 bg-white p-4 shadow-2xl sm:inset-x-auto sm:bottom-24 sm:right-6 sm:h-[560px] sm:w-[380px]"
    >
      <div className="flex items-center gap-3 border-b border-neutral-100 pb-3">
        <div className="h-8 w-8 animate-pulse rounded-lg bg-neutral-200" />
        <div className="space-y-1.5">
          <div className="h-3.5 w-28 animate-pulse rounded bg-neutral-200" />
          <div className="h-2.5 w-36 animate-pulse rounded bg-neutral-100" />
        </div>
      </div>
      <div className="flex-1 space-y-3 py-4">
        <div className="h-10 w-3/4 animate-pulse rounded-2xl bg-neutral-100" />
        <div className="ml-auto h-10 w-2/3 animate-pulse rounded-2xl bg-neutral-200/70" />
      </div>
      <div className="h-11 w-full animate-pulse rounded-xl bg-neutral-100" />
    </div>
  );
}

const ChatPanel = dynamic(() => import("@/components/chat/ChatPanel"), {
  ssr: false,
  loading: () => <ChatPanelSkeleton />,
});

export const HIDDEN_ROUTES = ["/login", "/register", "/knowledge", "/content/"];

export function ChatWidget() {
  const pathname = usePathname() || "/";
  const isHidden = HIDDEN_ROUTES.some((prefix) => pathname.startsWith(prefix));

  const {
    messages,
    isOpen,
    setIsOpen,
    isLoading,
    error,
    isOffline,
    articleSlug,
    articleTitle,
    scopeToArticle,
    setScopeToArticle,
    sendMessage,
    retryLast,
    clearChat,
    submitFeedback,
  } = useChat();

  const [showTooltip, setShowTooltip] = useState(false);
  const launcherRef = useRef<HTMLButtonElement>(null);
  const wasOpenRef = useRef(false);

  useEffect(() => {
    try {
      const seen = sessionStorage.getItem("ainative_chat_tooltip_seen");
      if (!seen && !isOpen) {
        setShowTooltip(true);
        const t = setTimeout(() => {
          setShowTooltip(false);
          sessionStorage.setItem("ainative_chat_tooltip_seen", "1");
        }, 4500);
        return () => clearTimeout(t);
      }
    } catch {
      // Ignore storage errors
    }
  }, [isOpen]);

  useEffect(() => {
    if (wasOpenRef.current && !isOpen) {
      launcherRef.current?.focus();
    }
    wasOpenRef.current = isOpen;
  }, [isOpen]);

  if (isHidden) {
    return null;
  }

  return (
    <>
      {isOpen && (
        <ChatPanel
          messages={messages}
          isLoading={isLoading}
          error={error}
          isOffline={isOffline}
          articleSlug={articleSlug}
          articleTitle={articleTitle}
          scopeToArticle={scopeToArticle}
          onToggleScope={() => setScopeToArticle((prev) => !prev)}
          onSend={sendMessage}
          onRetry={retryLast}
          onClear={clearChat}
          onClose={() => setIsOpen(false)}
          onFeedback={submitFeedback}
        />
      )}

      <div className="fixed bottom-4 right-4 z-40 sm:bottom-6 sm:right-6">
        {!isOpen && showTooltip && (
          <div
            role="status"
            className="animate-reveal pointer-events-none absolute right-0 bottom-16 whitespace-nowrap rounded-xl border border-neutral-200 bg-white px-3 py-1.5 text-xs font-medium text-neutral-800 shadow-lg"
          >
            Ask the Library
          </div>
        )}

        <button
          ref={launcherRef}
          type="button"
          onClick={() => {
            setShowTooltip(false);
            setIsOpen((prev) => !prev);
          }}
          onMouseEnter={() => {
            if (!isOpen) setShowTooltip(true);
          }}
          onMouseLeave={() => setShowTooltip(false)}
          aria-label={isOpen ? "Close chat assistant" : "Open chat assistant"}
          aria-expanded={isOpen}
          className="group relative flex h-14 w-14 items-center justify-center rounded-full bg-brand-600 text-white shadow-[0_8px_24px_rgba(111,66,34,0.32)] transition hover:scale-105 hover:bg-brand-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 active:scale-95"
        >
          {!isOpen && (
            <span
              aria-hidden="true"
              className="pointer-events-none absolute inset-0 rounded-full bg-brand-500/35 motion-safe:animate-ping"
              style={{ animationIterationCount: 3, animationDuration: "2s" }}
            />
          )}
          {isOpen ? (
            <X className="relative h-6 w-6" />
          ) : (
            <MessageCircle className="relative h-6 w-6" />
          )}
        </button>
      </div>
    </>
  );
}
