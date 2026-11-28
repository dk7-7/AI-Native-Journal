"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { usePathname } from "next/navigation";
import { useMutation } from "@tanstack/react-query";
import { knowledgeApi, publicApi } from "@/lib/api-client";
import { useAuth } from "@/lib/auth";
import type { AnswerKind, PublicChatAction, StructuredStep } from "@/types/public";

export interface ChatCitation {
  title: string;
  slug?: string;
  excerpt: string;
  pageNumber?: number;
}

export interface ChatMessageItem {
  id: string;
  role: "user" | "assistant";
  content: string;
  intent?: string;
  kind?: AnswerKind;
  headline?: string;
  flow?: string[];
  steps?: StructuredStep[];
  points?: string[];
  body?: string;
  tip?: string | null;
  sufficientContext?: boolean;
  citations?: ChatCitation[];
  actions?: PublicChatAction[];
  suggestions?: string[];
  qaId?: string;
  feedback?: 1 | -1;
  createdAt: number;
}

const STORAGE_KEY = "ainative_mini_chat_v1";

interface PersistedChatState {
  messages: ChatMessageItem[];
  isOpen: boolean;
  scopeToArticle: boolean;
}

function readStorage(): PersistedChatState | null {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<PersistedChatState>;
    return {
      messages: Array.isArray(parsed.messages) ? parsed.messages.slice(-30) : [],
      isOpen: Boolean(parsed.isOpen),
      scopeToArticle:
        typeof parsed.scopeToArticle === "boolean" ? parsed.scopeToArticle : true,
    };
  } catch {
    return null;
  }
}

function writeStorage(state: PersistedChatState) {
  try {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {
    // Ignore storage quota or private browsing errors
  }
}

export function useChat() {
  const pathname = usePathname() || "/";
  const { user } = useAuth();

  const currentRole: "visitor" | "user" | "editor" | "admin" =
    user?.role === "admin" || user?.role === "editor" || user?.role === "user"
      ? user.role
      : "visitor";

  const articleSlug = useMemo(() => {
    const match = pathname.match(/^\/articles\/([^/?#]+)$/);
    return match ? decodeURIComponent(match[1]) : null;
  }, [pathname]);

  const [messages, setMessages] = useState<ChatMessageItem[]>([]);
  const [isOpen, setIsOpen] = useState(false);
  const [scopeToArticle, setScopeToArticle] = useState(true);
  const [articleTitle, setArticleTitle] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isOffline, setIsOffline] = useState(false);
  const [hydrated, setHydrated] = useState(false);
  const lastFailedMessageRef = useRef<string | null>(null);

  useEffect(() => {
    const saved = readStorage();
    if (saved) {
      setMessages(saved.messages);
      setIsOpen(saved.isOpen);
      setScopeToArticle(saved.scopeToArticle);
    }
    setHydrated(true);
  }, []);

  useEffect(() => {
    if (!hydrated) return;
    writeStorage({ messages: messages.slice(-30), isOpen, scopeToArticle });
  }, [messages, isOpen, scopeToArticle, hydrated]);

  useEffect(() => {
    if (articleSlug) {
      setScopeToArticle(true);
      setArticleTitle(null);
    } else {
      setArticleTitle(null);
    }
  }, [articleSlug]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    setIsOffline(!window.navigator.onLine);
    const handleOnline = () => setIsOffline(false);
    const handleOffline = () => setIsOffline(true);
    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);
    return () => {
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
    };
  }, []);

  const sendMutation = useMutation({
    mutationFn: async (text: string) => {
      const history = messages.slice(-6).map((m) => ({
        role: m.role,
        content: m.content,
      }));
      const payload = {
        message: text,
        history,
        article_slug: articleSlug && scopeToArticle ? articleSlug : undefined,
        role: currentRole,
        current_route: pathname,
      };
      const streamMsgId = `assistant-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      let streamedText = "";
      let metaResult: Awaited<ReturnType<typeof publicApi.chat>> | null = null;

      try {
        await publicApi.chatStream(payload, {
          onToken: (tok) => {
            streamedText += tok;
            setMessages((prev) => {
              const exists = prev.some((m) => m.id === streamMsgId);
              if (!exists) {
                return [
                  ...prev,
                  {
                    id: streamMsgId,
                    role: "assistant",
                    content: streamedText,
                    createdAt: Date.now(),
                  },
                ];
              }
              return prev.map((m) =>
                m.id === streamMsgId ? { ...m, content: streamedText } : m
              );
            });
          },
          onMeta: (meta) => {
            metaResult = meta;
          },
        });
      } catch (sseErr: unknown) {
        const status = (sseErr as { response?: { status?: number } })?.response?.status;
        if (status === 429) throw sseErr;
        // Fallback to non-streaming JSON
        metaResult = await publicApi.chat(payload);
        streamedText = metaResult.answer;
      }

      const res = metaResult || {
        answer: streamedText,
        intent: "article_qa",
        sufficient_context: true,
        ai_generated: true,
        sources: [],
        actions: [],
        suggestions: [],
      };
      return {
        streamMsgId,
        answer: streamedText || res.answer,
        intent: res.intent,
        kind: res.kind,
        headline: res.headline,
        flow: res.flow || [],
        steps: res.steps || [],
        points: res.points || [],
        body: res.body || "",
        tip: res.tip ?? null,
        sufficientContext: res.sufficient_context,
        actions: res.actions || [],
        suggestions: res.suggestions || [],
        articleTitle: res.article_title || null,
        citations: (res.sources || []).map((s) => ({
          title: s.title,
          slug: s.slug || undefined,
          excerpt: s.excerpt,
        })),
      };
    },
    onSuccess: (data) => {
      lastFailedMessageRef.current = null;
      setError(null);
      if (data.articleTitle) {
        setArticleTitle(data.articleTitle);
      }
      setMessages((prev) => {
        const exists = prev.some((m) => m.id === data.streamMsgId);
        const finalMsg: ChatMessageItem = {
          id: data.streamMsgId,
          role: "assistant",
          content: data.answer,
          intent: data.intent,
          kind: data.kind,
          headline: data.headline,
          flow: data.flow,
          steps: data.steps,
          points: data.points,
          body: data.body,
          tip: data.tip,
          sufficientContext: data.sufficientContext,
          citations: data.citations,
          actions: data.actions,
          suggestions: data.suggestions,
          createdAt: Date.now(),
        };
        if (exists) {
          return prev.map((m) => (m.id === data.streamMsgId ? finalMsg : m));
        }
        return [...prev, finalMsg];
      });
    },
    onError: (err: unknown) => {
      const status = (err as { response?: { status?: number } })?.response?.status;
      if (status === 429) {
        setError("You're sending messages too quickly. Try again in a moment.");
      } else if (typeof window !== "undefined" && !window.navigator.onLine) {
        setError("You appear to be offline. Reconnect to continue chatting.");
      } else {
        setError("Unable to reach the assistant right now. Please try again.");
      }
    },
  });

  const sendMessage = useCallback(
    (rawText: string) => {
      const text = rawText.trim().slice(0, 500);
      if (!text || sendMutation.isPending) return;
      if (isOffline) {
        setError("You are offline. Please check your connection and retry.");
        lastFailedMessageRef.current = text;
        return;
      }

      setError(null);
      lastFailedMessageRef.current = text;
      setMessages((prev) => [
        ...prev,
        {
          id: `user-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
          role: "user",
          content: text,
          createdAt: Date.now(),
        },
      ]);
      sendMutation.mutate(text);
    },
    [isOffline, sendMutation]
  );

  const retryLast = useCallback(() => {
    const failed = lastFailedMessageRef.current;
    if (!failed || sendMutation.isPending) return;
    setError(null);
    sendMutation.mutate(failed);
  }, [sendMutation]);

  const clearChat = useCallback(() => {
    setMessages([]);
    setError(null);
    lastFailedMessageRef.current = null;
  }, []);

  const submitFeedback = useCallback(
    async (messageId: string, feedback: 1 | -1) => {
      let targetQaId: string | undefined;
      setMessages((prev) =>
        prev.map((m) => {
          if (m.id === messageId) {
            targetQaId = m.qaId;
            return { ...m, feedback };
          }
          return m;
        })
      );
      if (targetQaId) {
        try {
          await knowledgeApi.feedback(targetQaId, feedback);
        } catch {
          // Keep optimistic local feedback state
        }
      }
    },
    []
  );

  return {
    messages,
    isOpen,
    setIsOpen,
    isLoading: sendMutation.isPending,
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
  };
}
