import React from "react";
import { ArticleCard } from "@/components/public/ArticleCard";
import type { PublicArticleCard } from "@/types/public";

export function SkeletonCard({ layout = "grid" }: { layout?: "grid" | "list" }) {
  const isList = layout === "list";
  return (
    <div
      className={`animate-pulse overflow-hidden rounded-2xl border border-neutral-200 bg-white flex ${
        isList ? "flex-col sm:flex-row" : "flex-col"
      }`}
    >
      <div
        className={`bg-neutral-100 ${
          isList ? "h-40 sm:h-auto sm:w-56 shrink-0" : "h-44 w-full"
        }`}
      />
      <div className="flex-1 space-y-3 p-5">
        <div className="h-4 w-20 rounded-full bg-neutral-100" />
        <div className="h-5 w-4/5 rounded bg-neutral-100" />
        <div className="h-3 w-full rounded bg-neutral-100" />
        <div className="h-3 w-2/3 rounded bg-neutral-100" />
        <div className="flex justify-between border-t border-neutral-100 pt-3">
          <div className="h-3 w-24 rounded bg-neutral-100" />
          <div className="h-3 w-12 rounded bg-neutral-100" />
        </div>
      </div>
    </div>
  );
}

interface ArticleGridProps {
  articles: PublicArticleCard[];
  loading: boolean;
  viewMode: "grid" | "list";
}

export function ArticleGrid({
  articles,
  loading,
  viewMode,
}: ArticleGridProps) {
  if (loading) {
    return (
      <div
        className={
          viewMode === "list"
            ? "space-y-4"
            : "grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3"
        }
      >
        {Array.from({ length: 6 }).map((_, i) => (
          <SkeletonCard key={i} layout={viewMode} />
        ))}
      </div>
    );
  }

  return (
    <div
      className={
        viewMode === "list"
          ? "space-y-4"
          : "grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3"
      }
    >
      {articles.map((article, idx) => (
        <ArticleCard
          key={article.id}
          article={article}
          layout={viewMode}
          priority={idx < 3}
        />
      ))}
    </div>
  );
}
