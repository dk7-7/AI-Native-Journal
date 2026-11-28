import React from "react";
import Link from "next/link";
import { ArrowRight, FolderOpen } from "lucide-react";
import type { PublicCategory } from "@/types/public";

interface CategoryTilesProps {
  categories: PublicCategory[];
  loading?: boolean;
}

export function CategoryTiles({
  categories,
  loading = false,
}: CategoryTilesProps) {
  const visibleCategories = categories
    .filter((category) => category.slug !== "others" || category.article_count > 0)
    .sort((a, b) => {
      if (a.slug === "others") return 1;
      if (b.slug === "others") return -1;
      return a.name.localeCompare(b.name);
    });

  return (
    <section aria-labelledby="categories-heading" className="animate-reveal space-y-5">
      <div className="flex items-end justify-between">
        <div>
          <h2
            id="categories-heading"
            className="text-xl font-semibold tracking-tight text-neutral-900"
          >
            Explore by Category
          </h2>
          <p className="mt-1 text-sm text-neutral-600">
            Browse curated collections across core subjects.
          </p>
        </div>
        <Link
          href="/articles"
          className="text-sm font-medium text-brand-600 hover:text-brand-700"
        >
          All categories →
        </Link>
      </div>

      {loading ? (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div
              key={i}
              className="h-20 animate-pulse rounded-xl border border-neutral-200 bg-white p-4"
            >
              <div className="h-4 w-24 rounded bg-neutral-100" />
              <div className="mt-2 h-3 w-16 rounded bg-neutral-100" />
            </div>
          ))}
        </div>
      ) : visibleCategories.length === 0 ? (
        <div className="rounded-xl border border-neutral-200 bg-white p-6 text-center text-sm text-neutral-500">
          No categories available yet.
        </div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {visibleCategories.map((cat) => (
            <Link
              key={cat.id}
              href={`/articles?category=${encodeURIComponent(cat.slug)}`}
              className="group flex items-center justify-between rounded-xl border border-neutral-200 bg-white p-4 shadow-xs transition hover:-translate-y-0.5 hover:border-brand-300 hover:bg-brand-50/30"
            >
              <div className="min-w-0 pr-3">
                <div className="flex items-center gap-2">
                  <FolderOpen className="h-4 w-4 shrink-0 text-brand-600" />
                  <span className="truncate text-sm font-semibold text-neutral-900 group-hover:text-brand-600">
                    {cat.name}
                  </span>
                </div>
                <p className="mt-1 text-xs text-neutral-500">
                  {cat.article_count}{" "}
                  {cat.article_count === 1 ? "article" : "articles"}
                </p>
              </div>
              <ArrowRight className="h-4 w-4 shrink-0 text-neutral-300 transition-transform group-hover:translate-x-0.5 group-hover:text-brand-600" />
            </Link>
          ))}
        </div>
      )}
    </section>
  );
}
