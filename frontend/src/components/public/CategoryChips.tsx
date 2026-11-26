import React from "react";
import Link from "next/link";
import type { PublicCategory, PublicTag } from "@/types/public";

export function CategoryChips({
  categories,
  tags,
}: {
  categories: PublicCategory[];
  tags: PublicTag[];
}) {
  return (
    <section className="space-y-5">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {categories.map((cat) => (
          <Link
            key={cat.id}
            href={`/category/${cat.slug}`}
            className="rounded-2xl border border-neutral-200 p-4 bg-white hover:border-brand-300 hover:bg-brand-50/30 transition flex flex-col justify-between"
          >
            <div>
              <div className="flex items-center justify-between">
                <span className="font-semibold text-sm text-neutral-900">
                  {cat.name}
                </span>
                <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-brand-50 text-brand-600">
                  {cat.article_count}
                </span>
              </div>
              {cat.description && (
                <p className="text-xs text-neutral-500 mt-1.5 line-clamp-2">
                  {cat.description}
                </p>
              )}
            </div>
          </Link>
        ))}
      </div>

      {tags.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-neutral-400 mr-1">
            Topics:
          </span>
          {tags.map((t) => (
            <Link
              key={t.tag}
              href={`/tag/${encodeURIComponent(t.tag)}`}
              className="text-xs px-3 py-1 rounded-full border border-neutral-200 bg-white text-neutral-600 hover:border-brand-300 hover:bg-brand-50 hover:text-brand-600 transition"
            >
              #{t.tag} <span className="text-neutral-400">({t.article_count})</span>
            </Link>
          ))}
        </div>
      )}
    </section>
  );
}
