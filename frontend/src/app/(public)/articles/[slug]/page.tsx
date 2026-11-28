import React from "react";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { ArticleReaderClient } from "@/components/public/ArticleReaderClient";
import { resolveCoverUrl } from "@/lib/cover-url";
import { fetchPublicArticle } from "@/lib/public-server";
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
  const article = await fetchPublicArticle(slug);
  if (!article) {
    return {
      title: "Article Not Found",
      robots: { index: false, follow: false },
    };
  }
  const description = truncateDescription(
    article.summary || article.subtitle || article.title,
    155
  );
  const coverUrl = resolveCoverUrl(
    article.cover_image_srcset?.["1600w"] ?? article.cover_image_url
  );
  const ogImageUrl = coverUrl || DEFAULT_OG_IMAGE;
  const ogAlt = article.cover_image_alt || article.title;
  const canonicalPath = `/articles/${encodeURIComponent(article.slug)}`;

  return {
    title: article.title,
    description,
    alternates: {
      canonical: canonicalPath,
    },
    openGraph: {
      title: article.title,
      description,
      url: canonicalPath,
      siteName: DEFAULT_SITE_NAME,
      type: "article",
      publishedTime: article.published_at || undefined,
      modifiedTime: article.published_at || undefined,
      images: [
        {
          url: ogImageUrl,
          width: coverUrl ? (article.cover_image_width ?? 1600) : 512,
          height: coverUrl ? (article.cover_image_height ?? 900) : 512,
          alt: ogAlt,
        },
      ],
    },
    twitter: {
      card: "summary_large_image",
      title: article.title,
      description,
      images: [ogImageUrl],
    },
  };
}

export default async function SingleArticlePage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const article = await fetchPublicArticle(slug);
  if (!article) {
    notFound();
  }
  const siteUrl = getSiteUrl();
  const coverUrl = resolveCoverUrl(
    article.cover_image_srcset?.["1600w"] ?? article.cover_image_url
  );
  const articleUrl = `${siteUrl}/articles/${encodeURIComponent(article.slug)}`;
  const description = truncateDescription(
    article.summary || article.subtitle || article.title,
    155
  );

  const articleJsonLd: Record<string, unknown> = {
    "@context": "https://schema.org",
    "@type": "Article",
    headline: article.title,
    description,
    url: articleUrl,
    datePublished: article.published_at || undefined,
    dateModified: article.published_at || undefined,
    author: {
      "@type": "Person",
      name: article.author_name,
    },
    publisher: {
      "@type": "Organization",
      name: DEFAULT_SITE_NAME,
      logo: {
        "@type": "ImageObject",
        url: `${siteUrl}${DEFAULT_OG_IMAGE}`,
      },
    },
    image: coverUrl
      ? {
          "@type": "ImageObject",
          url: coverUrl,
          width: article.cover_image_width ?? 1600,
          height: article.cover_image_height ?? 900,
        }
      : `${siteUrl}${DEFAULT_OG_IMAGE}`,
  };

  const breadcrumbItems: Array<Record<string, unknown>> = [
    { "@type": "ListItem", position: 1, name: "Home", item: `${siteUrl}/` },
    { "@type": "ListItem", position: 2, name: "Articles", item: `${siteUrl}/articles` },
  ];
  if (article.category_name && article.category_slug) {
    breadcrumbItems.push({
      "@type": "ListItem",
      position: 3,
      name: article.category_name,
      item: `${siteUrl}/category/${encodeURIComponent(article.category_slug)}`,
    });
  }
  breadcrumbItems.push({
    "@type": "ListItem",
    position: breadcrumbItems.length + 1,
    name: article.title,
    item: articleUrl,
  });

  const breadcrumbJsonLd: Record<string, unknown> = {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: breadcrumbItems,
  };

  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: serializeJsonLd(articleJsonLd) }}
      />
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: serializeJsonLd(breadcrumbJsonLd) }}
      />
      <ArticleReaderClient article={article} />
    </>
  );
}
