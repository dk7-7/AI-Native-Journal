"use client";

import dynamic from "next/dynamic";

const NotificationsPageClient = dynamic(
  () => import("@/components/notifications/NotificationsPageClient"),
  {
    ssr: false,
    loading: () => (
      <div className="mx-auto max-w-4xl py-12 text-center text-xs text-neutral-400">
        Loading notifications...
      </div>
    ),
  }
);

export default function NotificationsPage() {
  return <NotificationsPageClient />;
}
