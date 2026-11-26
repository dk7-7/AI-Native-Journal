"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { BrandLogo } from "@/components/ui/BrandLogo";
import type { PublicCategory } from "@/types/public";

interface FooterProps {
  categories?: PublicCategory[];
}

export function Footer({ categories = [] }: FooterProps) {
  const pathname = usePathname();
  if (pathname === "/articles") {
    return null;
  }

  return (
    <footer className="border-t border-neutral-200 bg-neutral-50/70">
      <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
        <div className="grid gap-10 md:grid-cols-4">
          <div className="md:col-span-2">
            <Link href="/" className="inline-flex items-center gap-2.5 text-neutral-900">
              <BrandLogo className="h-8 w-8" />
              <span className="text-base font-semibold tracking-tight">
                AI-Native Journal
              </span>
            </Link>
            <p className="mt-3 max-w-sm text-sm leading-relaxed text-neutral-600">
              A human-governed, AI-assisted publishing platform and knowledge
              library where every piece is reviewed by an editor before publication.
            </p>
            <p className="mt-4 inline-flex items-center rounded-lg border border-brand-200 bg-brand-50 px-3 py-1.5 text-xs font-medium text-brand-700">
              Human-governed · AI-assisted · Editor-reviewed
            </p>
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-neutral-500">
              Topics
            </h3>
            <ul className="mt-3 space-y-2 text-sm">
              {categories.length > 0 ? (
                categories.slice(0, 5).map((cat) => (
                  <li key={cat.id}>
                    <Link
                      href={`/articles?category=${encodeURIComponent(cat.slug)}`}
                      className="text-neutral-600 transition-colors hover:text-brand-600"
                    >
                      {cat.name}
                    </Link>
                  </li>
                ))
              ) : (
                <li>
                  <Link
                    href="/articles"
                    className="text-neutral-600 transition-colors hover:text-brand-600"
                  >
                    Browse Topics
                  </Link>
                </li>
              )}
            </ul>
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-neutral-500">
              Quick Links
            </h3>
            <ul className="mt-3 space-y-2 text-sm">
              <li>
                <Link
                  href="/articles"
                  className="text-neutral-600 transition-colors hover:text-brand-600"
                >
                  Articles
                </Link>
              </li>
              <li>
                <Link
                  href="/register"
                  className="text-neutral-600 transition-colors hover:text-brand-600"
                >
                  Register
                </Link>
              </li>
              <li>
                <Link
                  href="/login"
                  className="text-neutral-600 transition-colors hover:text-brand-600"
                >
                  Sign in
                </Link>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-10 flex flex-col items-start justify-between gap-3 border-t border-neutral-200 pt-6 text-xs text-neutral-500 sm:flex-row sm:items-center">
          <p>© {new Date().getFullYear()} AI-Native Journal. All rights reserved.</p>
          <p>Human-governed publishing</p>
        </div>
      </div>
    </footer>
  );
}
