"use client";

import React, { useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import { Bell } from "lucide-react";
import { usePathname } from "next/navigation";
import { useNotifications } from "@/hooks/useNotifications";
import { useNotificationStream } from "@/components/notifications/NotificationToastProvider";

const NotificationDropdown = dynamic(
  () => import("@/components/notifications/NotificationDropdown"),
  { ssr: false }
);

export function NotificationBell() {
  const [open, setOpen] = useState(false);
  const [ringing, setRinging] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const pathname = usePathname();
  const { unreadCount } = useNotifications({ limit: 1 });
  const { lastArrivalAt } = useNotificationStream();

  // Subtle ring animation on arrival (respects prefers-reduced-motion)
  useEffect(() => {
    if (!lastArrivalAt) return;
    setRinging(true);
    const t = setTimeout(() => setRinging(false), 900);
    return () => clearTimeout(t);
  }, [lastArrivalAt]);

  // Close on navigation
  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  // Close on outside click
  useEffect(() => {
    if (!open) return;
    const onPointerDown = (e: MouseEvent) => {
      if (
        containerRef.current &&
        !containerRef.current.contains(e.target as Node)
      ) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onPointerDown);
    return () => document.removeEventListener("mousedown", onPointerDown);
  }, [open]);

  const handleClose = () => {
    setOpen(false);
    buttonRef.current?.focus();
  };

  const badgeText = unreadCount > 99 ? "99+" : String(unreadCount);

  return (
    <div ref={containerRef} className="relative">
      <button
        ref={buttonRef}
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        aria-haspopup="dialog"
        aria-label={`Notifications, ${unreadCount} unread`}
        className="relative flex h-10 w-10 items-center justify-center rounded-xl border border-neutral-200 bg-white text-neutral-700 transition hover:border-brand-300 hover:bg-brand-50 hover:text-brand-700 focus-visible:outline-2 focus-visible:outline-brand-600"
      >
        <Bell
          className={`h-4 w-4 ${ringing ? "motion-safe:animate-bounce text-brand-600" : ""}`}
        />
        {unreadCount > 0 && (
          <span className="absolute -right-1 -top-1 flex min-w-[18px] items-center justify-center rounded-full bg-brand-600 px-1 py-0.5 text-[10px] font-semibold leading-none text-white shadow-xs">
            {badgeText}
          </span>
        )}
      </button>

      {open && <NotificationDropdown onClose={handleClose} />}
    </div>
  );
}
