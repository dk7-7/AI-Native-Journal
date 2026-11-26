import React from "react";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { ArticleReaderClient } from "@/components/public/ArticleReaderClient";
import { resolveCoverUrl } from "@/lib/cover-url";
import { fetchPublicArticle } from "@/lib/public-server";

export const dynamic = "force-dynamic";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const article = await fetchPublicArticle(slug);
  if (!article) {
    return { title: "Article Not Found" };
  }
  const description = article.summary || article.subtitle || undefined;
  const ogImageUrl = resolveCoverUrl(
    article.cover_image_srcset?.["1600w"] ?? article.cover_image_url
  );
  return {
    title: `${article.title} | AI-Native Journal`,
    description,
    openGraph: {
      title: article.title,
      description,
      images: ogImageUrl
        ? [
            {
              url: ogImageUrl,
              width: article.cover_image_width ?? 1600,
              height: article.cover_image_height ?? 900,
              alt: article.cover_image_alt || article.title,
            },
          ]
        : undefined,
      type: "article",
    },
    twitter: {
      card: ogImageUrl ? "summary_large_image" : "summary",
      title: article.title,
      description,
      images: ogImageUrl ? [ogImageUrl] : undefined,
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
  const imageUrl = resolveCoverUrl(
    article.cover_image_srcset?.["1600w"] ?? article.cover_image_url
  );
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Article",
    headline: article.title,
    description: article.summary || article.subtitle || undefined,
    datePublished: article.published_at || undefined,
    author: {
      "@type": "Person",
      name: article.author_name,
    },
    ...(imageUrl
      ? {
          image: {
            "@type": "ImageObject",
            url: imageUrl,
            width: article.cover_image_width ?? 1600,
            height: article.cover_image_height ?? 900,
          },
        }
      : {}),
  };

  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
      />
      <ArticleReaderClient article={article} />
    </>
  );
}
