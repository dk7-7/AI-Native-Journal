"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  Bell,
  Check,
  CheckCheck,
  RotateCcw,
  Settings,
  Trash2,
} from "lucide-react";
import { notificationsApi } from "@/lib/api-client";
import { formatRelativeTime } from "@/hooks/useNotifications";
import { getNotificationIcon } from "@/components/notifications/NotificationDropdown";
import { ScrollFade } from "@/components/ui/ScrollFade";
import type { NotificationItem } from "@/types/notification";

const TYPE_FILTERS = [
  { value: "", label: "All types" },
  { value: "article_submitted", label: "Submitted" },
  { value: "article_approved", label: "Approved" },
  { value: "article_rejected", label: "Rejected" },
  { value: "article_published", label: "Published" },
  { value: "role_changed", label: "Role changes" },
  { value: "document_indexed", label: "Documents" },
];

function groupNotificationsByDay(items: NotificationItem[]) {
  const now = new Date();
  const todayStart = new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate()
  ).getTime();
  const yesterdayStart = todayStart - 86_400_000;

  const groups: Array<{ label: string; items: NotificationItem[] }> = [
    { label: "Today", items: [] },
    { label: "Yesterday", items: [] },
    { label: "Earlier", items: [] },
  ];

  for (const item of items) {
    const ts = new Date(item.created_at).getTime();
    if (ts >= todayStart) groups[0].items.push(item);
    else if (ts >= yesterdayStart) groups[1].items.push(item);
    else groups[2].items.push(item);
  }
  return groups.filter((g) => g.items.length > 0);
}

export default function NotificationsPageClient() {
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [typeFilter, setTypeFilter] = useState("");
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);

  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const sentinelRef = useRef<HTMLDivElement>(null);
  const router = useRouter();
  const queryClient = useQueryClient();

  const loadInitial = useCallback(async () => {
    setLoading(true);
    try {
      const res = await notificationsApi.list({
        limit: 20,
        unread_only: unreadOnly || undefined,
        type: typeFilter || undefined,
      });
      setItems(res.items);
      setNextCursor(res.next_cursor ?? null);
      setUnreadCount(res.unread_count);
    } finally {
      setLoading(false);
    }
  }, [unreadOnly, typeFilter]);

  useEffect(() => {
    loadInitial();
  }, [loadInitial]);

  const loadMore = useCallback(async () => {
    if (!nextCursor || loadingMore) return;
    setLoadingMore(true);
    try {
      const res = await notificationsApi.list({
        cursor: nextCursor,
        limit: 20,
        unread_only: unreadOnly || undefined,
        type: typeFilter || undefined,
      });
      setItems((prev) => [...prev, ...res.items]);
      setNextCursor(res.next_cursor ?? null);
      setUnreadCount(res.unread_count);
    } finally {
      setLoadingMore(false);
    }
  }, [nextCursor, loadingMore, unreadOnly, typeFilter]);

  // Attach IntersectionObserver to the scroll container, not window
  useEffect(() => {
    const root = scrollContainerRef.current;
    const target = sentinelRef.current;
    if (!root || !target || !nextCursor) return;

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0]?.isIntersecting) {
          loadMore();
        }
      },
      { root, threshold: 0.1 }
    );
    observer.observe(target);
    return () => observer.disconnect();
  }, [nextCursor, loadMore]);

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: ["notifications-unread"] });
    queryClient.invalidateQueries({ queryKey: ["notifications-list"] });
  };

  const markAllMut = useMutation({
    mutationFn: () => notificationsApi.markAllRead(),
    onSuccess: () => {
      setItems((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
      invalidateAll();
    },
  });

  const clearReadMut = useMutation({
    mutationFn: () => notificationsApi.clearRead(),
    onSuccess: () => {
      setItems((prev) => prev.filter((n) => !n.is_read));
      invalidateAll();
    },
  });

  const toggleRead = async (item: NotificationItem) => {
    const updated = item.is_read
      ? await notificationsApi.markUnread(item.id)
      : await notificationsApi.markRead(item.id);
    setItems((prev) => prev.map((n) => (n.id === item.id ? updated : n)));
    setUnreadCount((c) => (item.is_read ? c + 1 : Math.max(0, c - 1)));
    invalidateAll();
  };

  const deleteItem = async (item: NotificationItem) => {
    await notificationsApi.remove(item.id);
    setItems((prev) => prev.filter((n) => n.id !== item.id));
    if (!item.is_read) setUnreadCount((c) => Math.max(0, c - 1));
    invalidateAll();
  };

  const openItem = async (item: NotificationItem) => {
    if (!item.is_read) {
      await notificationsApi.markRead(item.id).catch(() => {});
      invalidateAll();
    }
    if (item.link) router.push(item.link);
  };

  const grouped = useMemo(() => groupNotificationsByDay(items), [items]);

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      {/* Fixed Page Heading */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-neutral-900">
            Notifications
          </h1>
          <p className="mt-0.5 text-sm text-neutral-500">
            Stay updated on reviews, publishing, documents, and account changes.
          </p>
        </div>

        <Link
          href="/settings/notifications"
          className="inline-flex h-10 items-center gap-2 self-start rounded-xl border border-neutral-200 bg-white px-4 text-xs font-medium text-neutral-700 transition hover:border-brand-300 hover:bg-brand-50 hover:text-brand-700"
        >
          <Settings className="h-4 w-4" />
          Preferences
        </Link>
      </div>

      {/* Filter Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-neutral-200 bg-white p-3.5 shadow-xs">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setUnreadOnly(false)}
            className={`h-9 rounded-xl px-3.5 text-xs font-medium transition ${
              !unreadOnly
                ? "bg-brand-600 text-white"
                : "border border-neutral-200 bg-white text-neutral-600 hover:bg-neutral-50"
            }`}
          >
            All
          </button>
          <button
            type="button"
            onClick={() => setUnreadOnly(true)}
            className={`h-9 rounded-xl px-3.5 text-xs font-medium transition ${
              unreadOnly
                ? "bg-brand-600 text-white"
                : "border border-neutral-200 bg-white text-neutral-600 hover:bg-neutral-50"
            }`}
          >
            Unread ({unreadCount})
          </button>
          <select
            aria-label="Filter by notification type"
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="h-9 rounded-xl border border-neutral-200 bg-white px-3 text-xs text-neutral-700 focus:border-brand-600 focus:outline-none"
          >
            {TYPE_FILTERS.map((f) => (
              <option key={f.value} value={f.value}>
                {f.label}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => markAllMut.mutate()}
            disabled={unreadCount === 0 || markAllMut.isPending}
            className="inline-flex h-9 items-center gap-1.5 rounded-xl border border-brand-200 bg-brand-50 px-3 text-xs font-medium text-brand-700 transition hover:bg-brand-100 disabled:opacity-50"
          >
            <CheckCheck className="h-3.5 w-3.5" />
            Mark all read
          </button>
          <button
            type="button"
            onClick={() => clearReadMut.mutate()}
            disabled={clearReadMut.isPending}
            className="inline-flex h-9 items-center gap-1.5 rounded-xl border border-neutral-200 bg-white px-3 text-xs font-medium text-neutral-600 transition hover:border-red-200 hover:bg-red-50 hover:text-red-600 disabled:opacity-50"
          >
            <Trash2 className="h-3.5 w-3.5" />
            Clear read
          </button>
        </div>
      </div>

      {/* Scrollable Grouped List */}
      <div className="overflow-hidden rounded-2xl border border-neutral-200 bg-white shadow-xs">
        <ScrollFade
          scrollRef={scrollContainerRef}
          ariaLabel="All notifications"
          className="max-h-[65vh] divide-y divide-neutral-100"
        >
          {loading ? (
            <div className="space-y-4 p-5">
              {Array.from({ length: 5 }).map((_, i) => (
                <div key={i} className="flex gap-3 animate-pulse">
                  <div className="h-9 w-9 rounded-xl bg-neutral-100" />
                  <div className="flex-1 space-y-2">
                    <div className="h-4 w-1/3 rounded bg-neutral-100" />
                    <div className="h-3 w-3/4 rounded bg-neutral-100" />
                  </div>
                </div>
              ))}
            </div>
          ) : grouped.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-16 px-4 text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-brand-50 text-brand-600">
                <Bell className="h-5 w-5" />
              </div>
              <p className="mt-3 text-sm font-medium text-neutral-800">
                You&apos;re all caught up
              </p>
              <p className="mt-1 text-xs text-neutral-500">
                Notifications matching your current filter will appear here.
              </p>
            </div>
          ) : (
            grouped.map((group) => (
              <div key={group.label}>
                <div className="sticky top-0 z-10 border-b border-neutral-100 bg-brand-50/60 px-5 py-2 text-[11px] font-semibold uppercase tracking-wider text-brand-700 backdrop-blur-xs">
                  {group.label}
                </div>
                <div className="divide-y divide-neutral-100">
                  {group.items.map((item) => (
                    <div
                      key={item.id}
                      className={`flex items-start gap-3.5 px-5 py-4 transition hover:bg-brand-50/30 ${
                        !item.is_read ? "bg-brand-50/20" : ""
                      }`}
                    >
                      <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-neutral-100 bg-white">
                        {getNotificationIcon(item.type)}
                      </span>
                      <button
                        type="button"
                        onClick={() => openItem(item)}
                        className="min-w-0 flex-1 text-left focus-visible:outline-2 focus-visible:outline-brand-600 rounded"
                      >
                        <div className="flex items-center gap-2">
                          {!item.is_read && (
                            <span
                              aria-hidden="true"
                              className="h-2 w-2 shrink-0 rounded-full bg-brand-600"
                            />
                          )}
                          <span
                            className={`text-sm ${
                              !item.is_read
                                ? "font-semibold text-neutral-900"
                                : "font-medium text-neutral-700"
                            }`}
                          >
                            {item.title}
                          </span>
                          <span className="text-[11px] text-neutral-400">
                            {formatRelativeTime(item.created_at)}
                          </span>
                        </div>
                        <p className="mt-1 text-xs leading-relaxed text-neutral-600">
                          {item.body}
                        </p>
                      </button>

                      <div className="flex shrink-0 items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => toggleRead(item)}
                          title={item.is_read ? "Mark unread" : "Mark read"}
                          aria-label={
                            item.is_read ? "Mark as unread" : "Mark as read"
                          }
                          className="flex h-9 w-9 items-center justify-center rounded-xl border border-neutral-200 bg-white text-neutral-600 transition hover:border-brand-300 hover:text-brand-600"
                        >
                          {item.is_read ? (
                            <RotateCcw className="h-3.5 w-3.5" />
                          ) : (
                            <Check className="h-3.5 w-3.5" />
                          )}
                        </button>
                        <button
                          type="button"
                          onClick={() => deleteItem(item)}
                          title="Delete notification"
                          aria-label="Delete notification"
                          className="flex h-9 w-9 items-center justify-center rounded-xl border border-neutral-200 bg-white text-neutral-400 transition hover:border-red-200 hover:bg-red-50 hover:text-red-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))
          )}

          {nextCursor && (
            <div ref={sentinelRef} className="p-4 text-center">
              <button
                type="button"
                onClick={loadMore}
                disabled={loadingMore}
                className="rounded-xl border border-neutral-200 bg-white px-4 py-2 text-xs font-medium text-neutral-700 hover:border-brand-300 hover:text-brand-600"
              >
                {loadingMore ? "Loading..." : "Load more"}
              </button>
            </div>
          )}
        </ScrollFade>
      </div>
    </div>
  );
}
