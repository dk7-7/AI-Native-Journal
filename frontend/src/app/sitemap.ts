import type { MetadataRoute } from "next";
import {
  fetchPublicArticles,
  fetchPublicCategories,
  fetchPublicTags,
} from "@/lib/public-server";
import { getSiteUrl } from "@/lib/seo";

export const revalidate = 60;

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const siteUrl = getSiteUrl();
  const entries: MetadataRoute.Sitemap = [
    {
      url: `${siteUrl}/`,
      changeFrequency: "daily",
      priority: 1.0,
    },
    {
      url: `${siteUrl}/articles`,
      changeFrequency: "daily",
      priority: 0.9,
    },
  ];

  // Fetch all published articles (paginated)
  let page = 1;
  const pageSize = 50;
  while (page <= 100) {
    const res = await fetchPublicArticles({ page, size: pageSize });
    if (!res.items.length) break;
    for (const article of res.items) {
      entries.push({
        url: `${siteUrl}/articles/${encodeURIComponent(article.slug)}`,
        lastModified: article.published_at ? new Date(article.published_at) : undefined,
        changeFrequency: "weekly",
        priority: 0.8,
      });
    }
    if (res.items.length < pageSize || page * pageSize >= res.total) break;
    page += 1;
  }

  const [categories, tags] = await Promise.all([
    fetchPublicCategories().catch(() => []),
    fetchPublicTags().catch(() => []),
  ]);

  for (const cat of categories) {
    entries.push({
      url: `${siteUrl}/category/${encodeURIComponent(cat.slug)}`,
      changeFrequency: "weekly",
      priority: 0.7,
    });
  }

  for (const t of tags) {
    entries.push({
      url: `${siteUrl}/tag/${encodeURIComponent(t.tag)}`,
      changeFrequency: "weekly",
      priority: 0.6,
    });
  }

  return entries;
}
