import React from "react";
import Link from "next/link";
import { FolderOpen, ArrowRight } from "lucide-react";
import type { PublicCategory } from "@/types/public";

interface CategoryTilesProps {
  categories: PublicCategory[];
}

export function CategoryTiles({ categories }: CategoryTilesProps) {
  if (categories.length === 0) {
    return null;
  }

  return (
    <section className="space-y-4">
      <div className="flex items-end justify-between">
        <div>
          <h2 className="text-xl font-semibold tracking-tight text-neutral-900">
            Browse by Topic
          </h2>
          <p className="mt-1 text-sm text-neutral-500">
            Explore curated collections across key subject areas.
          </p>
        </div>
        <Link
          href="/articles"
          className="text-sm font-medium text-brand-600 hover:text-brand-700"
        >
          All topics →
        </Link>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {categories.map((cat) => (
          <Link
            key={cat.id}
            href={`/articles?category=${encodeURIComponent(cat.slug)}`}
            className="group flex items-center justify-between rounded-2xl border border-neutral-200 bg-white p-4 transition-all hover:border-brand-300 hover:bg-brand-50/30"
          >
            <div className="min-w-0 pr-3">
              <div className="flex items-center gap-2">
                <FolderOpen className="h-4 w-4 shrink-0 text-brand-600" />
                <span className="truncate text-sm font-semibold text-neutral-900 group-hover:text-brand-600">
                  {cat.name}
                </span>
              </div>
              <p className="mt-1 text-xs text-neutral-500">
                {cat.article_count} {cat.article_count === 1 ? "article" : "articles"}
              </p>
            </div>
            <ArrowRight className="h-4 w-4 shrink-0 text-neutral-300 transition-transform group-hover:translate-x-0.5 group-hover:text-brand-600" />
          </Link>
        ))}
      </div>
    </section>
  );
}
