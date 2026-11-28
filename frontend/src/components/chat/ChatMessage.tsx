"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import ReactMarkdown from "react-markdown";
import remarkBreaks from "remark-breaks";
import { ArrowRight, Check, Copy, ThumbsDown, ThumbsUp } from "lucide-react";
import type { ChatCitation, ChatMessageItem } from "@/hooks/useChat";
import { CitationChips } from "@/components/chat/CitationChips";
import { StructuredAnswer } from "@/components/chat/StructuredAnswer";

function formatRelativeTime(ts: number): string {
  const diffSec = Math.max(0, Math.floor((Date.now() - ts) / 1000));
  if (diffSec < 45) return "just now";
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  return `${Math.floor(diffHr / 24)}d ago`;
}

function renderInlineMarkdown(
  text: string,
  citations?: ChatCitation[]
): React.ReactNode[] {
  // Parse **bold**, `inline code`, [label](url), and [1] citation markers safely without raw HTML
  const tokenRegex =
    /(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\((?:https?:\/\/|\/)[^)\s]+\)|\[\d+\])/g;
  const parts = text.split(tokenRegex);

  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={idx} className="font-semibold">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code
          key={idx}
          className="rounded bg-neutral-200/70 px-1 py-0.5 font-mono text-[12px] text-neutral-800"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    const citMatch = part.match(/^\[(\d+)\]$/);
    if (citMatch) {
      const citIdx = Number(citMatch[1]) - 1;
      const target = citations && citations[citIdx];
      if (target?.slug) {
        return (
          <Link
            key={idx}
            href={`/articles/${target.slug}`}
            title={target.title}
            className="mx-0.5 inline-flex items-center rounded bg-brand-100 px-1 py-0.2 text-[11px] font-semibold text-brand-700 hover:bg-brand-200"
          >
            {part}
          </Link>
        );
      }
      return (
        <span
          key={idx}
          className="mx-0.5 inline-flex items-center rounded bg-brand-50 px-1 text-[11px] font-semibold text-brand-700"
        >
          {part}
        </span>
      );
    }
    const linkMatch = part.match(
      /^\[([^\]]+)\]\(((?:https?:\/\/|\/)[^)\s]+)\)$/
    );
    if (linkMatch) {
      const [, label, href] = linkMatch;
      if (href.startsWith("http")) {
        return (
          <a
            key={idx}
            href={href}
            target="_blank"
            rel="noopener noreferrer"
            className="underline decoration-brand-400 underline-offset-2 hover:text-brand-700"
          >
            {label}
          </a>
        );
      }
      return (
        <Link
          key={idx}
          href={href}
          className="underline decoration-brand-400 underline-offset-2 hover:text-brand-700"
        >
          {label}
        </Link>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function SafeMarkdown({
  content,
  citations,
}: {
  content: string;
  citations?: ChatCitation[];
}) {
  const lines = content.split(/\r?\n/);
  const blocks: React.ReactNode[] = [];
  let listType: "ul" | "ol" | null = null;
  let listItems: string[] = [];

  const flushList = (keyPrefix: number) => {
    if (listItems.length === 0 || !listType) return;
    const Tag = listType;
    blocks.push(
      <Tag
        key={`list-${keyPrefix}`}
        className={`my-1 space-y-1 pl-4 ${
          listType === "ul" ? "list-disc" : "list-decimal"
        }`}
      >
        {listItems.map((item, i) => (
          <li key={i}>{renderInlineMarkdown(item, citations)}</li>
        ))}
      </Tag>
    );
    listItems = [];
    listType = null;
  };

  lines.forEach((line, idx) => {
    const trimmed = line.trim();
    const bulletMatch = trimmed.match(/^[-*]\s+(.+)$/);
    const numberedMatch = trimmed.match(/^\d+\.\s+(.+)$/);

    if (bulletMatch) {
      if (listType === "ol") flushList(idx);
      listType = "ul";
      listItems.push(bulletMatch[1]);
    } else if (numberedMatch) {
      if (listType === "ul") flushList(idx);
      listType = "ol";
      listItems.push(numberedMatch[1]);
    } else {
      flushList(idx);
      if (trimmed) {
        blocks.push(
          <p key={`p-${idx}`} className={blocks.length > 0 ? "mt-1.5" : ""}>
            {renderInlineMarkdown(trimmed, citations)}
          </p>
        );
      }
    }
  });
  flushList(lines.length);

  return <>{blocks}</>;
}

export function TypingIndicator() {
  return (
    <div className="animate-chat-message flex justify-start">
      <div
        aria-label="Assistant is typing"
        className="inline-flex items-center gap-1.5 rounded-2xl rounded-bl-sm bg-[#f5f5f5] px-3.5 py-2.5 text-neutral-500"
      >
        <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-brand-500 [animation-delay:0ms]" />
        <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-brand-500 [animation-delay:150ms]" />
        <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-brand-500 [animation-delay:300ms]" />
      </div>
    </div>
  );
}

interface ChatMessageProps {
  message: ChatMessageItem;
  isConsecutive?: boolean;
  onFeedback: (messageId: string, feedback: 1 | -1) => void;
  onSelectSuggestion?: (text: string) => void;
}

export const ChatMessage = React.memo(function ChatMessage({
  message,
  isConsecutive = false,
  onFeedback,
  onSelectSuggestion,
}: ChatMessageProps) {
  const router = useRouter();
  const [copied, setCopied] = useState(false);
  const [showMeta, setShowMeta] = useState(false);
  const isUser = message.role === "user";
  const spacingClass = isConsecutive ? "mt-1.5" : "mt-3";

  if (isUser) {
    return (
      <div
        className={`animate-chat-message group flex flex-col items-end ${spacingClass}`}
        onClick={() => setShowMeta((v) => !v)}
      >
        <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-brand-600 px-3.5 py-2.5 text-[14px] leading-[1.55] text-white shadow-xs">
          {message.content}
        </div>
        <span
          className={`mt-0.5 pr-1 text-[10px] text-neutral-400 transition-opacity ${
            showMeta ? "opacity-100" : "opacity-0 group-hover:opacity-100"
          }`}
        >
          {formatRelativeTime(message.createdAt)}
        </span>
      </div>
    );
  }

  const insufficient = message.sufficientContext === false;

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Ignore clipboard failures
    }
  };

  return (
    <div
      className={`animate-chat-message group flex flex-col items-start gap-1.5 ${spacingClass}`}
      onClick={() => setShowMeta((v) => !v)}
    >
      <div className="max-w-[85%] rounded-2xl rounded-bl-sm bg-[#f5f5f5] px-3.5 py-2.5 text-[14px] leading-[1.55] text-neutral-900">
        {message.headline ? (
          <StructuredAnswer data={message} />
        ) : (
          <div className="space-y-1.5 text-[13.5px] leading-[1.5] text-neutral-900">
            <ReactMarkdown
              remarkPlugins={[remarkBreaks]}
              components={{
                p: ({ children }) => <p className="leading-[1.55]">{children}</p>,
                ul: ({ children }) => (
                  <ul className="list-disc space-y-1 pl-4 text-[13px]">{children}</ul>
                ),
                ol: ({ children }) => (
                  <ol className="list-decimal space-y-1 pl-4 text-[13px]">{children}</ol>
                ),
                li: ({ children }) => <li className="leading-[1.45]">{children}</li>,
                a: ({ href, children }) =>
                  href && href.startsWith("/") ? (
                    <Link
                      href={href}
                      className="underline decoration-brand-400 underline-offset-2 hover:text-brand-700"
                    >
                      {children}
                    </Link>
                  ) : (
                    <a
                      href={href}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="underline decoration-brand-400 underline-offset-2 hover:text-brand-700"
                    >
                      {children}
                    </a>
                  ),
              }}
            >
              {message.content}
            </ReactMarkdown>
          </div>
        )}
      </div>

      {/* Citation chips only when sufficientContext is true and sources exist */}
      {message.citations && (
        <CitationChips
          citations={message.citations}
          sufficientContext={!insufficient}
          intent={message.intent}
        />
      )}

      {/* Action navigation chips for product_help */}
      {!insufficient && message.actions && message.actions.length > 0 && (
        <div className="flex max-w-[85%] flex-wrap gap-1.5 pl-0.5">
          {message.actions.map((act) => (
            <button
              key={act.href}
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                router.push(act.href);
              }}
              className="inline-flex items-center gap-1 rounded-full border border-brand-200 bg-brand-50 px-2.5 py-1 text-[11px] font-medium text-brand-700 transition hover:border-brand-300 hover:bg-brand-100"
            >
              <span>{act.label}</span>
              <ArrowRight className="h-3 w-3 shrink-0" />
            </button>
          ))}
        </div>
      )}

      {/* Follow-up suggestion chips */}
      {message.suggestions && message.suggestions.length > 0 && (
        <div className="flex max-w-[85%] flex-wrap gap-1.5 pt-0.5">
          {message.suggestions.slice(0, 3).map((sug) => (
            <button
              key={sug}
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onSelectSuggestion?.(sug);
              }}
              className="rounded-xl border border-neutral-200 bg-white px-2.5 py-1 text-left text-xs font-medium text-neutral-700 transition hover:border-brand-300 hover:bg-brand-50 hover:text-brand-800"
            >
              {sug}
            </button>
          ))}
        </div>
      )}

      {/* Feedback + Copy + Timestamp on sufficient answers */}
      {!insufficient && (
        <div className="flex items-center gap-1 pl-0.5">
          {message.feedback !== undefined ? (
            <span className="px-1 text-[11px] font-medium text-neutral-500">
              Thanks for the feedback
            </span>
          ) : (
            <>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  onFeedback(message.id, 1);
                }}
                aria-label="Helpful answer"
                className="flex min-h-8 min-w-8 items-center justify-center rounded-md text-neutral-400 transition hover:bg-neutral-100 hover:text-neutral-700"
              >
                <ThumbsUp className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  onFeedback(message.id, -1);
                }}
                aria-label="Unhelpful answer"
                className="flex min-h-8 min-w-8 items-center justify-center rounded-md text-neutral-400 transition hover:bg-neutral-100 hover:text-neutral-700"
              >
                <ThumbsDown className="h-3.5 w-3.5" />
              </button>
            </>
          )}

          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              handleCopy();
            }}
            aria-label={copied ? "Copied answer" : "Copy answer"}
            title={copied ? "Copied" : "Copy"}
            className="flex min-h-8 min-w-8 items-center justify-center rounded-md text-neutral-400 transition hover:bg-neutral-100 hover:text-neutral-700"
          >
            {copied ? (
              <Check className="h-3.5 w-3.5 text-emerald-600" />
            ) : (
              <Copy className="h-3.5 w-3.5" />
            )}
          </button>

          <span
            className={`pl-1 text-[10px] text-neutral-400 transition-opacity ${
              showMeta ? "opacity-100" : "opacity-0 group-hover:opacity-100"
            }`}
          >
            {formatRelativeTime(message.createdAt)}
          </span>
        </div>
      )}
    </div>
  );
});
