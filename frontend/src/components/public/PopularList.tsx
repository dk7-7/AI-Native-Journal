import React from "react";
import Link from "next/link";
import { TrendingUp, Eye, Clock } from "lucide-react";
import type { PublicArticleCard } from "@/types/public";

interface PopularListProps {
  articles: PublicArticleCard[];
}

export function PopularList({ articles }: PopularListProps) {
  if (articles.length === 0) {
    return null;
  }

  return (
    <section className="rounded-2xl border border-neutral-200 bg-white p-6">
      <div className="flex items-center justify-between border-b border-neutral-100 pb-4">
        <div className="flex items-center gap-2">
          <TrendingUp className="h-4 w-4 text-brand-600" />
          <h2 className="text-base font-semibold tracking-tight text-neutral-900">
            Popular This Week
          </h2>
        </div>
        <Link
          href="/articles?sort=popular"
          className="text-xs font-medium text-brand-600 hover:text-brand-700"
        >
          See all →
        </Link>
      </div>

      <ol className="divide-y divide-neutral-100">
        {articles.slice(0, 5).map((article, idx) => (
          <li key={article.id} className="py-3.5 first:pt-4 last:pb-0">
            <Link
              href={`/articles/${article.slug}`}
              className="group flex items-start gap-3.5"
            >
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-xs font-semibold text-brand-600 border border-brand-200/80">
                {idx + 1}
              </span>
              <div className="min-w-0 flex-1">
                <h3 className="line-clamp-2 text-sm font-medium leading-snug text-neutral-900 transition-colors group-hover:text-brand-600">
                  {article.title}
                </h3>
                <div className="mt-1.5 flex flex-wrap items-center gap-3 text-xs text-neutral-500">
                  {article.category_name && (
                    <span className="font-medium text-neutral-600">
                      {article.category_name}
                    </span>
                  )}
                  <span className="inline-flex items-center gap-1">
                    <Clock className="h-3 w-3" />
                    {article.read_time_minutes} min
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <Eye className="h-3 w-3" />
                    {article.view_count}
                  </span>
                </div>
              </div>
            </Link>
          </li>
        ))}
      </ol>
    </section>
  );
}
