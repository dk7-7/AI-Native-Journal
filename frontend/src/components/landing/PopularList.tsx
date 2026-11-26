import React from "react";
import Link from "next/link";
import { Clock, Eye, Hash, TrendingUp } from "lucide-react";
import { CoverImage } from "@/components/ui/CoverImage";
import type { PublicArticleCard, PublicTag } from "@/types/public";

interface PopularListProps {
  articles: PublicArticleCard[];
  tags: PublicTag[];
  loading?: boolean;
}

export function PopularList({
  articles,
  tags,
  loading = false,
}: PopularListProps) {
  return (
    <section
      aria-labelledby="popular-heading"
      className="animate-reveal grid grid-cols-1 gap-6 lg:grid-cols-12"
    >
      {/* Left: Most-viewed articles */}
      <div className="rounded-xl border border-neutral-200 bg-white p-6 shadow-xs lg:col-span-7">
        <div className="flex items-center justify-between border-b border-neutral-100 pb-4">
          <div className="flex items-center gap-2">
            <TrendingUp className="h-4 w-4 text-brand-600" />
            <h2
              id="popular-heading"
              className="text-lg font-semibold tracking-tight text-neutral-900"
            >
              Popular Articles
            </h2>
          </div>
          <Link
            href="/articles?sort=popular"
            className="text-xs font-medium text-brand-600 hover:text-brand-700"
          >
            Most viewed →
          </Link>
        </div>

        {loading ? (
          <div className="divide-y divide-neutral-100">
            {Array.from({ length: 5 }).map((_, i) => (
              <div key={i} className="flex gap-3 py-3.5 animate-pulse">
                <div className="h-6 w-6 rounded-lg bg-neutral-100" />
                <div className="flex-1 space-y-2">
                  <div className="h-4 w-3/4 rounded bg-neutral-100" />
                  <div className="h-3 w-1/3 rounded bg-neutral-100" />
                </div>
              </div>
            ))}
          </div>
        ) : articles.length === 0 ? (
          <p className="py-8 text-center text-sm text-neutral-500">
            No popular articles recorded yet.
          </p>
        ) : (
          <ol className="divide-y divide-neutral-100">
            {articles.slice(0, 5).map((article, idx) => (
              <li key={article.id} className="py-3.5 first:pt-4 last:pb-0">
                <Link
                  href={`/articles/${article.slug}`}
                  className="group flex items-start gap-3"
                >
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-lg border border-brand-200 bg-brand-50 text-xs font-semibold text-brand-600 mt-0.5">
                    {idx + 1}
                  </span>
                  <div className="h-12 w-12 shrink-0 overflow-hidden rounded-lg border border-neutral-100">
                    <CoverImage
                      src={
                        article.cover_image_srcset?.["400w"] ??
                        article.cover_image_url
                      }
                      alt=""
                      blurDataURL={article.cover_image_blur}
                      aspect="square"
                      compactFallback
                      categorySlug={article.category_slug}
                      sizes="48px"
                      className="h-full w-full"
                    />
                  </div>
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
        )}
      </div>

      {/* Right: Tag cloud */}
      <div className="rounded-xl border border-neutral-200 bg-white p-6 shadow-xs lg:col-span-5">
        <div className="flex items-center justify-between border-b border-neutral-100 pb-4">
          <div className="flex items-center gap-2">
            <Hash className="h-4 w-4 text-brand-600" />
            <h2 className="text-lg font-semibold tracking-tight text-neutral-900">
              Topic Tags
            </h2>
          </div>
          <Link
            href="/articles"
            className="text-xs font-medium text-brand-600 hover:text-brand-700"
          >
            Browse all →
          </Link>
        </div>

        {loading ? (
          <div className="mt-4 flex flex-wrap gap-2 animate-pulse">
            {Array.from({ length: 8 }).map((_, i) => (
              <div key={i} className="h-7 w-20 rounded-full bg-neutral-100" />
            ))}
          </div>
        ) : tags.length === 0 ? (
          <p className="py-8 text-center text-sm text-neutral-500">
            No tags available yet.
          </p>
        ) : (
          <div className="mt-4 flex flex-wrap gap-2">
            {tags.slice(0, 18).map((t) => (
              <Link
                key={t.tag}
                href={`/articles?tag=${encodeURIComponent(t.tag)}`}
                className="inline-flex items-center gap-1.5 rounded-full border border-neutral-200 bg-neutral-50 px-3 py-1.5 text-xs font-medium text-neutral-700 transition hover:border-brand-300 hover:bg-brand-50 hover:text-brand-700"
              >
                <span>#{t.tag}</span>
                <span className="text-[10px] text-neutral-400">
                  {t.article_count}
                </span>
              </Link>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
