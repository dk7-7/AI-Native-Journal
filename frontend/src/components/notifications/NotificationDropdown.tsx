"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Bell,
  Check,
  CheckCheck,
  FileCheck2,
  FileText,
  FileX2,
  Settings,
  Shield,
  Trash2,
  UserCheck,
} from "lucide-react";
import { ScrollFade } from "@/components/ui/ScrollFade";
import { formatRelativeTime, useNotifications } from "@/hooks/useNotifications";
import type { NotificationItem } from "@/types/notification";

interface NotificationDropdownProps {
  onClose: () => void;
}

export function getNotificationIcon(type: string) {
  switch (type) {
    case "article_approved":
    case "article_published":
      return <FileCheck2 className="h-4 w-4 text-emerald-600" />;
    case "article_rejected":
    case "document_failed":
      return <FileX2 className="h-4 w-4 text-red-600" />;
    case "role_changed":
    case "account_status_changed":
      return <Shield className="h-4 w-4 text-brand-600" />;
    case "welcome":
      return <UserCheck className="h-4 w-4 text-brand-600" />;
    case "article_submitted":
    case "article_unpublished":
    case "article_reset":
    case "document_indexed":
    default:
      return <FileText className="h-4 w-4 text-brand-600" />;
  }
}

export default function NotificationDropdown({
  onClose,
}: NotificationDropdownProps) {
  const [tab, setTab] = useState<"all" | "unread">("all");
  const router = useRouter();
  const panelRef = useRef<HTMLDivElement>(null);

  const {
    items,
    isLoading,
    unreadCount,
    markRead,
    markAllRead,
    removeNotification,
  } = useNotifications({ unreadOnly: tab === "unread", limit: 15 });

  // Focus first interactive element on open and trap Tab inside dialog
  useEffect(() => {
    const panel = panelRef.current;
    if (!panel) return;
    const focusables = panel.querySelectorAll<HTMLElement>(
      'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])'
    );
    focusables[0]?.focus();

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
        return;
      }
      if (e.key === "Tab" && focusables.length > 0) {
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  const handleOpenItem = async (item: NotificationItem) => {
    if (!item.is_read) {
      await markRead(item.id).catch(() => {});
    }
    onClose();
    if (item.link) {
      router.push(item.link);
    }
  };

  return (
    <div
      ref={panelRef}
      role="dialog"
      aria-label="Notifications"
      className="absolute right-0 top-12 z-50 w-[380px] max-sm:fixed max-sm:inset-x-3 max-sm:top-16 max-sm:w-auto overflow-hidden rounded-2xl border border-neutral-200 bg-white shadow-xl"
    >
      {/* Header */}
      <div className="flex items-center justify-between border-b border-neutral-100 px-4 py-3">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-semibold text-neutral-900">
            Notifications
          </h2>
          {unreadCount > 0 && (
            <span className="rounded-full bg-brand-50 px-2 py-0.5 text-[11px] font-semibold text-brand-700">
              {unreadCount}
            </span>
          )}
        </div>
        <div className="flex items-center gap-1.5">
          {unreadCount > 0 && (
            <button
              type="button"
              onClick={() => markAllRead()}
              className="inline-flex h-8 items-center gap-1 rounded-lg px-2 text-xs font-medium text-brand-600 hover:bg-brand-50 hover:text-brand-700 focus-visible:outline-2 focus-visible:outline-brand-600"
            >
              <CheckCheck className="h-3.5 w-3.5" />
              Mark all as read
            </button>
          )}
          <Link
            href="/settings/notifications"
            onClick={onClose}
            aria-label="Notification preferences"
            className="flex h-8 w-8 items-center justify-center rounded-lg text-neutral-500 hover:bg-neutral-100 hover:text-neutral-800 focus-visible:outline-2 focus-visible:outline-brand-600"
          >
            <Settings className="h-4 w-4" />
          </Link>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 border-b border-neutral-100 bg-neutral-50/50 px-4 py-2">
        {(["all", "unread"] as const).map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className={`rounded-lg px-3 py-1 text-xs font-medium capitalize transition focus-visible:outline-2 focus-visible:outline-brand-600 ${
              tab === t
                ? "bg-brand-600 text-white"
                : "text-neutral-600 hover:bg-white hover:text-neutral-900"
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      {/* List */}
      <div aria-live="polite">
        <ScrollFade
          ariaLabel="Notification items"
          className="max-h-96 divide-y divide-neutral-100"
        >
          {isLoading ? (
            <div className="space-y-3 p-4">
              {Array.from({ length: 4 }).map((_, i) => (
                <div key={i} className="flex gap-3 animate-pulse">
                  <div className="h-8 w-8 shrink-0 rounded-lg bg-neutral-100" />
                  <div className="flex-1 space-y-1.5">
                    <div className="h-3.5 w-2/3 rounded bg-neutral-100" />
                    <div className="h-3 w-full rounded bg-neutral-100" />
                  </div>
                </div>
              ))}
            </div>
          ) : items.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-10 px-4 text-center">
              <div className="flex h-11 w-11 items-center justify-center rounded-full bg-brand-50 text-brand-600">
                <Bell className="h-5 w-5" />
              </div>
              <p className="mt-3 text-sm font-medium text-neutral-800">
                You&apos;re all caught up
              </p>
              <p className="mt-1 text-xs text-neutral-500">
                No {tab === "unread" ? "unread " : ""}notifications right now.
              </p>
            </div>
          ) : (
            items.map((item) => (
              <div
                key={item.id}
                className={`group flex items-start gap-3 px-4 py-3 transition hover:bg-brand-50/40 ${
                  !item.is_read ? "bg-brand-50/20" : ""
                }`}
              >
                <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-neutral-100 bg-white">
                  {getNotificationIcon(item.type)}
                </span>
                <button
                  type="button"
                  onClick={() => handleOpenItem(item)}
                  className="min-w-0 flex-1 text-left focus-visible:outline-2 focus-visible:outline-brand-600 rounded"
                >
                  <div className="flex items-center gap-1.5">
                    {!item.is_read && (
                      <span
                        aria-hidden="true"
                        className="h-2 w-2 shrink-0 rounded-full bg-brand-600"
                      />
                    )}
                    <span
                      className={`truncate text-xs ${
                        !item.is_read
                          ? "font-semibold text-neutral-900"
                          : "font-medium text-neutral-700"
                      }`}
                    >
                      {item.title}
                    </span>
                  </div>
                  <p className="mt-0.5 line-clamp-1 text-xs text-neutral-600">
                    {item.body}
                  </p>
                  <span className="mt-1 block text-[11px] text-neutral-400">
                    {formatRelativeTime(item.created_at)}
                  </span>
                </button>
                <div className="flex shrink-0 items-center gap-1 opacity-0 transition group-hover:opacity-100 group-focus-within:opacity-100">
                  {!item.is_read && (
                    <button
                      type="button"
                      onClick={() => markRead(item.id)}
                      title="Mark as read"
                      aria-label="Mark as read"
                      className="flex h-7 w-7 items-center justify-center rounded-lg text-neutral-500 hover:bg-white hover:text-brand-600"
                    >
                      <Check className="h-3.5 w-3.5" />
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => removeNotification(item.id)}
                    title="Delete notification"
                    aria-label="Delete notification"
                    className="flex h-7 w-7 items-center justify-center rounded-lg text-neutral-400 hover:bg-white hover:text-red-600"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))
          )}
        </ScrollFade>
      </div>

      {/* Footer */}
      <div className="border-t border-neutral-100 bg-neutral-50/70 px-4 py-2.5 text-center">
        <Link
          href="/notifications"
          onClick={onClose}
          className="text-xs font-medium text-brand-600 hover:text-brand-700 focus-visible:outline-2 focus-visible:outline-brand-600"
        >
          View all notifications
        </Link>
      </div>
    </div>
  );
}
