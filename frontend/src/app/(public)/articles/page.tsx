import React from "react";
import type { Metadata } from "next";
import {
  fetchPublicArticles,
  fetchPublicCategories,
  fetchPublicTags,
} from "@/lib/public-server";
import { ArticlesBrowserClient } from "@/components/public/ArticlesBrowserClient";
import {
  DEFAULT_OG_IMAGE,
  DEFAULT_SITE_NAME,
  truncateDescription,
} from "@/lib/seo";

export const revalidate = 60;

export async function generateMetadata({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}): Promise<Metadata> {
  const sp = await searchParams;
  const q = typeof sp.q === "string" ? sp.q.trim() : "";
  const category = typeof sp.category === "string" ? sp.category.trim() : "";
  const tag = typeof sp.tag === "string" ? sp.tag.trim() : "";
  const title = q
    ? `Articles matching "${q}"`
    : category
    ? `${category} Articles`
    : tag
    ? `#${tag} Articles`
    : "All Published Articles";
  const description = truncateDescription(
    q
      ? `Browse published articles in AI-Native Journal matching "${q}".`
      : category
      ? `Explore editor-reviewed articles in the ${category} category on AI-Native Journal.`
      : tag
      ? `Explore published articles tagged #${tag} on AI-Native Journal.`
      : "Browse all editor-reviewed articles published on AI-Native Journal by category, tag, or semantic relevance.",
    155
  );
  return {
    title,
    description,
    alternates: {
      canonical: "/articles",
    },
    openGraph: {
      title: `${title} | ${DEFAULT_SITE_NAME}`,
      description,
      url: "/articles",
      type: "website",
      siteName: DEFAULT_SITE_NAME,
      images: [{ url: DEFAULT_OG_IMAGE, width: 512, height: 512, alt: DEFAULT_SITE_NAME }],
    },
    twitter: {
      card: "summary_large_image",
      title: `${title} | ${DEFAULT_SITE_NAME}`,
      description,
      images: [DEFAULT_OG_IMAGE],
    },
  };
}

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

export default async function AllArticlesPage({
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
    typeof sp.sort === "string"
      ? sp.sort
      : q
      ? "relevant"
      : "newest";
  const page = typeof sp.page === "string" ? Math.max(1, Number(sp.page) || 1) : 1;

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
    />
  );
}
