import React from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { ArticleCard } from "@/components/public/ArticleCard";
import { SkeletonCard } from "@/components/public/ArticleGrid";
import type { PublicArticleCard } from "@/types/public";

interface LatestArticlesProps {
  articles: PublicArticleCard[];
  loading?: boolean;
}

export function LatestArticles({
  articles,
  loading = false,
}: LatestArticlesProps) {
  return (
    <section aria-labelledby="latest-articles-heading" className="animate-reveal space-y-6">
      <div className="flex items-end justify-between border-b border-neutral-200 pb-4">
        <div>
          <h2
            id="latest-articles-heading"
            className="text-2xl font-semibold tracking-tight text-neutral-900"
          >
            Latest Articles
          </h2>
          <p className="mt-1 text-sm text-neutral-600">
            Recently reviewed and published pieces from our contributors.
          </p>
        </div>
        <Link
          href="/articles"
          className="inline-flex items-center gap-1 text-sm font-medium text-brand-600 hover:text-brand-700"
        >
          View all
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>

      {loading ? (
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <SkeletonCard key={i} />
          ))}
        </div>
      ) : articles.length > 0 ? (
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
          {articles.slice(0, 6).map((article) => (
            <ArticleCard key={article.id} article={article} />
          ))}
        </div>
      ) : (
        <div className="rounded-xl border border-neutral-200 bg-white p-10 text-center text-sm text-neutral-500">
          No published articles yet.
        </div>
      )}
    </section>
  );
}
