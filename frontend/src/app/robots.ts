import type { MetadataRoute } from "next";
import { getSiteUrl } from "@/lib/seo";

export default function robots(): MetadataRoute.Robots {
  const siteUrl = getSiteUrl();
  return {
    rules: [
      {
        userAgent: "*",
        allow: ["/", "/articles", "/category/", "/tag/"],
        disallow: [
          "/dashboard",
          "/content",
          "/approvals",
          "/knowledge",
          "/media",
          "/agents",
          "/activity",
          "/admin",
          "/notifications",
          "/settings",
          "/login",
          "/register",
        ],
      },
    ],
    sitemap: `${siteUrl}/sitemap.xml`,
  };
}
