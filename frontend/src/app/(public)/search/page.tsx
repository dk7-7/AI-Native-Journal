import React from "react";
import type { Metadata } from "next";
import { ArticleCard } from "@/components/public/ArticleCard";
import { AskLibraryBox } from "@/components/public/AskLibraryBox";
import { fetchPublicArticles } from "@/lib/public-server";
import {
  DEFAULT_OG_IMAGE,
  DEFAULT_SITE_NAME,
  truncateDescription,
} from "@/lib/seo";

export const dynamic = "force-dynamic";

export async function generateMetadata({
  searchParams,
}: {
  searchParams: Promise<{ q?: string }>;
}): Promise<Metadata> {
  const sp = await searchParams;
  const q = (sp.q || "").trim();
  const title = q ? `Search: ${q}` : "Search Published Articles";
  const description = truncateDescription(
    q
      ? `Semantic search results for "${q}" across published articles in ${DEFAULT_SITE_NAME}.`
      : `Search published articles semantically and ask grounded questions in ${DEFAULT_SITE_NAME}.`,
    155
  );

  return {
    title,
    description,
    alternates: {
      canonical: "/search",
    },
    ...(q
      ? {
          robots: {
            index: false,
            follow: false,
          },
        }
      : {}),
    openGraph: {
      title: `${title} | ${DEFAULT_SITE_NAME}`,
      description,
      url: "/search",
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

export default async function SearchPage({
  searchParams,
}: {
  searchParams: Promise<{ q?: string }>;
}) {
  const sp = await searchParams;
  const q = (sp.q || "").trim();
  const data = q
    ? await fetchPublicArticles({ q, size: 18 })
    : { items: [], total: 0, page: 1, size: 18 };

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-10 space-y-8">
      <div className="border-b border-neutral-200 pb-5 space-y-3">
        <div className="text-xs font-medium uppercase tracking-wider text-brand-600">
          Semantic Search
        </div>
        <h1 className="text-2xl font-semibold text-neutral-900">
          {q ? `Results for “${q}”` : "Search Published Articles"}
        </h1>

        <form action="/search" method="GET" className="flex gap-2.5 max-w-xl">
          <input
            type="text"
            name="q"
            defaultValue={q}
            placeholder='Try "how do plants get energy"...'
            className="flex-1 px-4 py-2.5 rounded-xl border border-neutral-200 bg-neutral-50 text-sm focus:bg-white focus:outline-none focus:border-brand-600 transition"
          />
          <button
            type="submit"
            className="px-5 py-2.5 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-sm font-medium transition"
          >
            Search
          </button>
        </form>
      </div>

      {q && (
        <div className="space-y-4">
          <div className="text-xs text-neutral-500">
            Found {data.total} matching published article(s)
          </div>
          {data.items.length === 0 ? (
            <div className="rounded-2xl border border-neutral-200 p-10 text-center text-xs text-neutral-400">
              No matching published articles found.
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
              {data.items.map((article) => (
                <ArticleCard key={article.id} article={article} />
              ))}
            </div>
          )}
        </div>
      )}

      <AskLibraryBox />
    </div>
  );
}
