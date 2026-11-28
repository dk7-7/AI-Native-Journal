import React from "react";
import type { Metadata } from "next";
import { fetchPublicCategories, fetchPublicLanding } from "@/lib/public-server";
import { LandingClient } from "@/components/landing/LandingClient";
import { Footer } from "@/components/public/Footer";
import {
  DEFAULT_DESCRIPTION,
  DEFAULT_OG_IMAGE,
  DEFAULT_SITE_NAME,
  getSiteUrl,
  serializeJsonLd,
} from "@/lib/seo";

export const revalidate = 60;

export const metadata: Metadata = {
  title: `${DEFAULT_SITE_NAME} — Human-Governed, AI-Assisted Publishing`,
  description: DEFAULT_DESCRIPTION,
  alternates: {
    canonical: "/",
  },
  openGraph: {
    title: `${DEFAULT_SITE_NAME} — Human-Governed Publishing & Knowledge Library`,
    description:
      "Every article is written with AI-assisted clarity and approved by an independent human editor before publication.",
    url: "/",
    type: "website",
    siteName: DEFAULT_SITE_NAME,
    images: [{ url: DEFAULT_OG_IMAGE, width: 512, height: 512, alt: DEFAULT_SITE_NAME }],
  },
  twitter: {
    card: "summary_large_image",
    title: `${DEFAULT_SITE_NAME} — Human-Governed, AI-Assisted Publishing`,
    description: DEFAULT_DESCRIPTION,
    images: [DEFAULT_OG_IMAGE],
  },
};

export default async function PublicLandingPage() {
  const [initialData, categories] = await Promise.all([
    fetchPublicLanding().catch(() => undefined),
    fetchPublicCategories().catch(() => []),
  ]);
  const siteUrl = getSiteUrl();
  const websiteJsonLd = {
    "@context": "https://schema.org",
    "@type": "WebSite",
    name: DEFAULT_SITE_NAME,
    url: siteUrl,
    potentialAction: {
      "@type": "SearchAction",
      target: `${siteUrl}/search?q={search_term_string}`,
      "query-input": "required name=search_term_string",
    },
  };

  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: serializeJsonLd(websiteJsonLd) }}
      />
      <LandingClient initialData={initialData} />
      <Footer categories={initialData?.categories ?? categories} />
    </>
  );
}
