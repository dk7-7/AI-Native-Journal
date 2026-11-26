import React from "react";
import {
  fetchPublicArticles,
  fetchPublicCategories,
  fetchPublicTags,
} from "@/lib/public-server";
import { ArticlesBrowserClient } from "@/components/public/ArticlesBrowserClient";

export const dynamic = "force-dynamic";

function resolveFromDate(preset: string): string | undefined {
  if (!preset || preset === "any") return undefined;
  const now = new Date();
  if (preset === "week") {
    now.setDate(now.getDate() - 7);
    return now.toISOString();
  }
  if (preset === "month") {
    now.setMonth(now.getMonth() - 1);
    return now.toISOString();
  }
  if (preset === "year") {
    now.setFullYear(now.getFullYear() - 1);
    return now.toISOString();
  }
  return preset;
}

export default async function WorkspaceAllArticlesPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const sp = await searchParams;
  const q = typeof sp.q === "string" ? sp.q : "";
  const category = typeof sp.category === "string" ? sp.category : "";
  const rawTag = typeof sp.tag === "string" ? sp.tag : "";
  const selectedTags = rawTag
    ? rawTag
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean)
    : [];
  const fromPreset = typeof sp.from === "string" ? sp.from : "any";
  const sort =
    typeof sp.sort === "string" ? sp.sort : q ? "relevant" : "newest";
  const page =
    typeof sp.page === "string" ? Math.max(1, Number(sp.page) || 1) : 1;

  const computedFrom = resolveFromDate(fromPreset);

  const [articlesData, categories, tags] = await Promise.all([
    fetchPublicArticles({
      q: q || undefined,
      category: category || undefined,
      tag: rawTag || undefined,
      from: computedFrom,
      sort,
      page,
      page_size: 12,
    }).catch(() => ({ items: [], total: 0, page: 1, size: 12 })),
    fetchPublicCategories().catch(() => []),
    fetchPublicTags().catch(() => []),
  ]);

  return (
    <ArticlesBrowserClient
      initialItems={articlesData.items}
      total={articlesData.total}
      page={articlesData.page}
      size={articlesData.size}
      categories={categories}
      tags={tags}
      initialQuery={q}
      initialCategory={category}
      initialTags={selectedTags}
      initialSort={sort}
      initialDatePreset={fromPreset}
      basePath="/all-articles"
    />
  );
}
