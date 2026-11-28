import React from "react";
import { HeaderNav } from "@/components/public/HeaderNav";

export default function PublicLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="relative flex min-h-screen flex-col text-neutral-900">
      <div className="relative z-10 flex min-h-dvh flex-col">
        <HeaderNav />
        <main className="flex min-h-0 flex-1 flex-col">{children}</main>
      </div>
    </div>
  );
}
