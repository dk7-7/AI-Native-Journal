import React from "react";
import { HeaderNav } from "@/components/public/HeaderNav";
import { Footer } from "@/components/public/Footer";
import { fetchPublicCategories } from "@/lib/public-server";

export default async function PublicLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const categories = await fetchPublicCategories().catch(() => []);

  return (
    <div className="relative flex min-h-screen flex-col text-neutral-900">
      <div className="relative z-10 flex min-h-dvh flex-col">
        <HeaderNav />
        <main className="flex min-h-0 flex-1 flex-col">{children}</main>
        <Footer categories={categories} />
      </div>
    </div>
  );
}
