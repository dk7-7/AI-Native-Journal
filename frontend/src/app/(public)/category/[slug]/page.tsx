import React from "react";
import type { Metadata } from "next";
import Link from "next/link";
import { ArticleCard } from "@/components/public/ArticleCard";
import { fetchPublicArticles, fetchPublicCategories } from "@/lib/public-server";
import {
  DEFAULT_OG_IMAGE,
  DEFAULT_SITE_NAME,
  getSiteUrl,
  serializeJsonLd,
  truncateDescription,
} from "@/lib/seo";

export const revalidate = 60;

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const categories = await fetchPublicCategories();
  const cat = categories.find((c) => c.slug === slug);
  const name = cat?.name || slug;
  const description = truncateDescription(
    cat?.description ||
      `Read published articles in ${name} on ${DEFAULT_SITE_NAME}.`,
    155
  );
  const canonicalPath = `/category/${encodeURIComponent(slug)}`;

  return {
    title: `${name} Articles`,
    description,
    alternates: {
      canonical: canonicalPath,
    },
    openGraph: {
      title: `${name} | ${DEFAULT_SITE_NAME}`,
      description,
      url: canonicalPath,
      type: "website",
      siteName: DEFAULT_SITE_NAME,
      images: [{ url: DEFAULT_OG_IMAGE, width: 512, height: 512, alt: name }],
    },
    twitter: {
      card: "summary_large_image",
      title: `${name} | ${DEFAULT_SITE_NAME}`,
      description,
      images: [DEFAULT_OG_IMAGE],
    },
  };
}

export default async function CategoryPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const [data, categories] = await Promise.all([
    fetchPublicArticles({ category: slug, size: 24 }),
    fetchPublicCategories(),
  ]);
  const cat = categories.find((c) => c.slug === slug);
  const siteUrl = getSiteUrl();
  const catName = cat?.name || slug;
  const breadcrumbJsonLd = {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: [
      { "@type": "ListItem", position: 1, name: "Home", item: `${siteUrl}/` },
      { "@type": "ListItem", position: 2, name: "Articles", item: `${siteUrl}/articles` },
      {
        "@type": "ListItem",
        position: 3,
        name: catName,
        item: `${siteUrl}/category/${encodeURIComponent(slug)}`,
      },
    ],
  };

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-10 space-y-6">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: serializeJsonLd(breadcrumbJsonLd) }}
      />
      <div className="border-b border-neutral-200 pb-4 flex items-end justify-between gap-4">
        <div>
          <div className="text-xs font-medium uppercase tracking-wider text-brand-600">
            Category
          </div>
          <h1 className="text-2xl font-semibold text-neutral-900 mt-1">
            {cat?.name || slug}
          </h1>
          {cat?.description && (
            <p className="text-sm text-neutral-500 mt-1">{cat.description}</p>
          )}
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
          No published articles in this category yet.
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
