import React from "react";
import type { Metadata } from "next";
import Link from "next/link";
import { ArticleCard } from "@/components/public/ArticleCard";
import { fetchPublicArticles } from "@/lib/public-server";
import {
  DEFAULT_OG_IMAGE,
  DEFAULT_SITE_NAME,
  truncateDescription,
} from "@/lib/seo";

export const revalidate = 60;

export async function generateMetadata({
  params,
}: {
  params: Promise<{ tag: string }>;
}): Promise<Metadata> {
  const { tag } = await params;
  const decodedTag = decodeURIComponent(tag);
  const canonicalPath = `/tag/${encodeURIComponent(decodedTag)}`;
  const description = truncateDescription(
    `Explore published articles tagged #${decodedTag} on ${DEFAULT_SITE_NAME}.`,
    155
  );

  return {
    title: `#${decodedTag}`,
    description,
    alternates: {
      canonical: canonicalPath,
    },
    openGraph: {
      title: `#${decodedTag} | ${DEFAULT_SITE_NAME}`,
      description,
      url: canonicalPath,
      type: "website",
      siteName: DEFAULT_SITE_NAME,
      images: [{ url: DEFAULT_OG_IMAGE, width: 512, height: 512, alt: `#${decodedTag}` }],
    },
    twitter: {
      card: "summary_large_image",
      title: `#${decodedTag} | ${DEFAULT_SITE_NAME}`,
      description,
      images: [DEFAULT_OG_IMAGE],
    },
  };
}

export default async function TagPage({
  params,
}: {
  params: Promise<{ tag: string }>;
}) {
  const { tag } = await params;
  const decodedTag = decodeURIComponent(tag);
  const data = await fetchPublicArticles({ tag: decodedTag, size: 24 });

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-10 space-y-6">
      <div className="border-b border-neutral-200 pb-4 flex items-end justify-between gap-4">
        <div>
          <div className="text-xs font-medium uppercase tracking-wider text-brand-600">
            Topic Tag
          </div>
          <h1 className="text-2xl font-semibold text-neutral-900 mt-1">
            #{decodedTag}
          </h1>
        </div>
        <Link
          href="/articles"
          className="text-xs font-medium text-brand-600 hover:text-brand-700"
        >
          All Articles
        </Link>
      </div>

      {data.items.length === 0 ? (
        <div className="rounded-2xl border border-neutral-200 p-12 text-center text-xs text-neutral-400">
          No published articles tagged with #{decodedTag}.
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {data.items.map((article) => (
            <ArticleCard key={article.id} article={article} />
          ))}
        </div>
      )}
    </div>
  );
}
