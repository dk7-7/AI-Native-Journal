"use client";

import dynamic from "next/dynamic";

const NotificationSettingsClient = dynamic(
  () => import("@/components/notifications/NotificationSettingsClient"),
  {
    ssr: false,
    loading: () => (
      <div className="mx-auto max-w-3xl py-12 text-center text-xs text-neutral-400">
        Loading preferences...
      </div>
    ),
  }
);

export default function NotificationSettingsPage() {
  return <NotificationSettingsClient />;
}
