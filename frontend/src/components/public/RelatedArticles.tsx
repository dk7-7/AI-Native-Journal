import React from "react";
import { ArticleCard } from "@/components/public/ArticleCard";
import type { PublicArticleCard } from "@/types/public";

export function RelatedArticles({ articles }: { articles: PublicArticleCard[] }) {
  if (!articles || articles.length === 0) return null;

  return (
    <section className="pt-8 border-t border-neutral-200 space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">Related Articles</h2>
        <span className="text-xs text-neutral-400">
          Matched by content similarity
        </span>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {articles.map((a) => (
          <ArticleCard key={a.id} article={a} />
        ))}
      </div>
    </section>
  );
}
