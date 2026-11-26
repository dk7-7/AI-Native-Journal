import React from "react";

export default function PublicLoading() {
  return (
    <div className="mx-auto w-full max-w-6xl space-y-6 px-4 py-10 sm:px-6">
      <div className="h-9 w-56 animate-pulse rounded-xl bg-neutral-200/70" />
      <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 6 }).map((_, i) => (
          <div
            key={i}
            className="h-52 animate-pulse rounded-2xl border border-neutral-200/70 bg-white/80 p-5"
          />
        ))}
      </div>
    </div>
  );
}
