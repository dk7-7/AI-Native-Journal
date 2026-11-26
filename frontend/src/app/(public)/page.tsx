import React from "react";
import type { Metadata } from "next";
import { fetchPublicLanding } from "@/lib/public-server";
import { LandingClient } from "@/components/landing/LandingClient";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "AI-Native Journal — Human-Governed, AI-Assisted Publishing",
  description:
    "Knowledge, written by people, sharpened by AI. Read editor-reviewed articles, search semantically, and ask grounded questions across our library.",
  openGraph: {
    title: "AI-Native Journal — Human-Governed Publishing & Knowledge Library",
    description:
      "Every article is written with AI-assisted clarity and approved by an independent human editor before publication.",
    type: "website",
    siteName: "AI-Native Journal",
  },
};

export default async function PublicLandingPage() {
  const initialData = await fetchPublicLanding().catch(() => undefined);
  return <LandingClient initialData={initialData} />;
}
