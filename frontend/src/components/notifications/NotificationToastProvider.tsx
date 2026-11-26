"use client";

import React, { createContext, useContext, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Bell, X, ArrowRight } from "lucide-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth";
import { getStoredToken, notificationsApi } from "@/lib/api-client";
import type { NotificationItem } from "@/types/notification";

interface ToastEntry {
  id: string;
  notification: NotificationItem;
  paused: boolean;
}

interface NotificationStreamContextValue {
  lastArrivalAt: number;
  dismissToast: (id: string) => void;
}

const NotificationStreamContext =
  createContext<NotificationStreamContextValue>({
    lastArrivalAt: 0,
    dismissToast: () => {},
  });

export function useNotificationStream() {
  return useContext(NotificationStreamContext);
}

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

export function NotificationToastProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [toasts, setToasts] = useState<ToastEntry[]>([]);
  const [lastArrivalAt, setLastArrivalAt] = useState(0);
  const baseTitleRef = useRef<string>("AI-Native Journal");

  const { data: unreadData } = useQuery({
    queryKey: ["notifications-unread"],
    queryFn: notificationsApi.unreadCount,
    enabled: !!user,
    staleTime: 5_000,
    refetchInterval: user ? 15_000 : false,
  });

  const unreadCount = unreadData?.unread_count ?? 0;

  // Update browser tab title with unread count
  useEffect(() => {
    if (typeof document === "undefined") return;
    if (!document.title.startsWith("(")) {
      baseTitleRef.current = document.title || "AI-Native Journal";
    }
    if (user && unreadCount > 0) {
      document.title = `(${unreadCount > 99 ? "99+" : unreadCount}) ${baseTitleRef.current}`;
    } else {
      document.title = baseTitleRef.current;
    }
  }, [unreadCount, user]);

  // Open fetch-based SSE stream while signed in, with exponential backoff
  useEffect(() => {
    if (!user) {
      setToasts([]);
      return;
    }
    const token = getStoredToken();
    if (!token) return;

    let cancelled = false;
    let controller: AbortController | null = null;
    let retryMs = 1500;
    let timer: ReturnType<typeof setTimeout> | null = null;

    const pushToast = (notif: NotificationItem) => {
      setLastArrivalAt(Date.now());
      setToasts((prev) => {
        if (prev.some((t) => t.id === notif.id)) return prev;
        return [{ id: notif.id, notification: notif, paused: false }, ...prev].slice(
          0,
          3
        );
      });
    };

    const connect = async () => {
      if (cancelled) return;
      controller = new AbortController();
      try {
        const res = await fetch(`${API_BASE}/notifications/stream`, {
          headers: {
            Authorization: `Bearer ${token}`,
            Accept: "text/event-stream",
          },
          signal: controller.signal,
        });
        if (!res.ok || !res.body) {
          throw new Error(`SSE status ${res.status}`);
        }
        retryMs = 1500;
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (!cancelled) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const frames = buffer.split("\n\n");
          buffer = frames.pop() ?? "";

          for (const frame of frames) {
            if (!frame.trim() || frame.startsWith(":")) continue;
            let eventName = "message";
            let dataLine = "";
            for (const line of frame.split("\n")) {
              if (line.startsWith("event:")) {
                eventName = line.slice(6).trim();
              } else if (line.startsWith("data:")) {
                dataLine += line.slice(5).trim();
              }
            }
            if (!dataLine) continue;
            try {
              const parsed = JSON.parse(dataLine);
              if (eventName === "unread_count") {
                queryClient.setQueryData(["notifications-unread"], parsed);
              } else if (eventName === "notification") {
                pushToast(parsed as NotificationItem);
                queryClient.invalidateQueries({
                  queryKey: ["notifications-list"],
                });
                queryClient.invalidateQueries({
                  queryKey: ["notifications-unread"],
                });
                if (
                  parsed.type === "article_submitted" ||
                  parsed.type === "article_approved" ||
                  parsed.type === "article_rejected"
                ) {
                  queryClient.invalidateQueries({
                    queryKey: ["pending-approvals"],
                  });
                }
              }
            } catch {
              // ignore malformed SSE frame
            }
          }
        }
      } catch {
        // Fallback polling in useQuery handles updates while reconnecting
      }

      if (!cancelled) {
        timer = setTimeout(connect, retryMs);
        retryMs = Math.min(retryMs * 2, 30_000);
      }
    };

    connect();

    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
      controller?.abort();
    };
  }, [user, queryClient]);

  // Auto-dismiss toasts after 6s unless hovered
  useEffect(() => {
    if (toasts.length === 0) return;
    const interval = setInterval(() => {
      setToasts((prev) =>
        prev.filter((t) => {
          if (t.paused) return true;
          const age = Date.now() - new Date(t.notification.created_at).getTime();
          return age < 6000;
        })
      );
    }, 1000);
    return () => clearInterval(interval);
  }, [toasts.length]);

  const dismissToast = (id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  return (
    <NotificationStreamContext.Provider value={{ lastArrivalAt, dismissToast }}>
      {children}
      {toasts.length > 0 && (
        <div
          aria-label="Notification alerts"
          className="fixed bottom-5 left-5 z-50 flex w-80 max-w-[calc(100vw-2.5rem)] flex-col gap-2.5"
        >
          {toasts.map(({ id, notification }) => (
            <div
              key={id}
              role="status"
              aria-live="polite"
              onMouseEnter={() =>
                setToasts((prev) =>
                  prev.map((t) => (t.id === id ? { ...t, paused: true } : t))
                )
              }
              onMouseLeave={() =>
                setToasts((prev) =>
                  prev.map((t) => (t.id === id ? { ...t, paused: false } : t))
                )
              }
              className="rounded-xl border border-brand-200 bg-white p-3.5 shadow-lg transition hover:border-brand-300"
            >
              <div className="flex items-start gap-2.5">
                <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
                  <Bell className="h-3.5 w-3.5" />
                </span>
                <div className="min-w-0 flex-1">
                  <div className="text-xs font-semibold text-neutral-900">
                    {notification.title}
                  </div>
                  <p className="mt-0.5 line-clamp-2 text-xs text-neutral-600">
                    {notification.body}
                  </p>
                  {notification.link && (
                    <Link
                      href={notification.link}
                      onClick={() => dismissToast(id)}
                      className="mt-1.5 inline-flex items-center gap-1 text-[11px] font-medium text-brand-600 hover:text-brand-700"
                    >
                      Open <ArrowRight className="h-3 w-3" />
                    </Link>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => dismissToast(id)}
                  aria-label="Dismiss notification"
                  className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-neutral-400 hover:bg-neutral-100 hover:text-neutral-700"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </NotificationStreamContext.Provider>
  );
}
