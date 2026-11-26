import React from "react";

export default function DashboardLoading() {
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="h-24 animate-pulse rounded-2xl border border-neutral-200/70 bg-white/80" />
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <div
            key={i}
            className="h-24 animate-pulse rounded-2xl border border-neutral-200/70 bg-white/80"
          />
        ))}
      </div>
      <div className="h-64 animate-pulse rounded-2xl border border-neutral-200/70 bg-white/80" />
    </div>
  );
}
