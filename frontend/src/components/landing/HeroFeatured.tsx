"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { ArrowRight, Clock, Play, Search, ShieldCheck } from "lucide-react";
import { CoverImage } from "@/components/ui/CoverImage";
import type { PublicArticleCard } from "@/types/public";

const Hero3DBackground = dynamic(
  () => import("@/components/landing/Hero3DBackground"),
  { ssr: false }
);

interface HeroFeaturedProps {
  article?: PublicArticleCard | null;
  loading?: boolean;
  onWatchIntro?: () => void;
}

export function HeroFeatured({
  article,
  loading = false,
  onWatchIntro,
}: HeroFeaturedProps) {
  const [query, setQuery] = useState("");
  const router = useRouter();

  function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) {
      router.push("/articles");
      return;
    }
    router.push(`/articles?q=${encodeURIComponent(trimmed)}`);
  }

  return (
    <section
      aria-label="Featured publication"
      className="relative overflow-hidden rounded-2xl border border-neutral-200/80 bg-white/40 px-5 py-10 shadow-xs sm:px-8 lg:px-10 lg:py-12"
    >
      <Suspense fallback={null}>
        <Hero3DBackground />
      </Suspense>

      <div className="relative z-10 grid grid-cols-1 items-center gap-10 lg:grid-cols-12">
        {/* Left: Editorial headline, subheading, search bar, and CTAs with WCAG AA radial contrast mask */}
        <div className="relative space-y-6 rounded-2xl p-2 lg:col-span-6">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -inset-6 -z-10 bg-[radial-gradient(ellipse_at_center,rgba(255,255,255,0.95)_38%,rgba(255,255,255,0.65)_72%,transparent_100%)]"
          />
          <div className="inline-flex items-center gap-1.5 rounded-full border border-brand-200 bg-brand-50 px-3 py-1 text-xs font-medium text-brand-700">
            <ShieldCheck className="h-3.5 w-3.5 text-brand-600" />
            Human-governed editorial library
          </div>

          <h1 className="text-3xl font-bold tracking-tight text-neutral-900 sm:text-4xl lg:text-[2.65rem] lg:leading-[1.15]">
            Knowledge, written by people, sharpened by AI
          </h1>

          <p className="max-w-xl text-base leading-relaxed text-neutral-600">
            Every article in AI-Native Journal is authored with AI-assisted
            clarity and approved by an independent human editor before
            publication—so you can read and search with confidence.
          </p>

          <form onSubmit={handleSearch} className="flex flex-col gap-2.5 sm:flex-row">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-neutral-400" />
              <input
                type="search"
                aria-label="Search published articles"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search articles by topic or question..."
                className="w-full rounded-xl border border-neutral-200 bg-white py-3 pl-10 pr-4 text-sm text-neutral-900 placeholder:text-neutral-400 shadow-xs transition focus:border-brand-600 focus:outline-none"
              />
            </div>
            <button
              type="submit"
              className="rounded-xl bg-neutral-900 px-5 py-3 text-sm font-medium text-white transition hover:bg-neutral-800"
            >
              Search
            </button>
          </form>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Link
              href="/articles"
              className="inline-flex items-center gap-2 rounded-xl border border-neutral-200 bg-white px-5 py-2.5 text-sm font-medium text-neutral-800 shadow-xs transition hover:border-brand-300 hover:text-brand-600"
            >
              Browse articles
            </Link>
            <Link
              href="/register"
              className="inline-flex items-center gap-2 rounded-xl bg-brand-600 px-5 py-2.5 text-sm font-medium text-white shadow-xs transition hover:bg-brand-700"
            >
              Start writing
              <ArrowRight className="h-4 w-4" />
            </Link>
            {onWatchIntro && (
              <button
                type="button"
                onClick={onWatchIntro}
                className="inline-flex items-center gap-1.5 rounded-xl border border-neutral-200 bg-white px-4 py-2.5 text-sm font-medium text-neutral-700 shadow-xs transition hover:border-brand-300 hover:text-brand-600"
              >
                <Play className="h-3.5 w-3.5 text-brand-600" />
                Watch intro
              </button>
            )}
          </div>
        </div>

        {/* Right: Featured article card */}
        <div className="lg:col-span-6">
          {loading ? (
            <div className="animate-pulse overflow-hidden rounded-xl border border-neutral-200 bg-white shadow-xs">
              <div className="h-56 w-full bg-neutral-100" />
              <div className="space-y-3 p-6">
                <div className="h-4 w-24 rounded-full bg-neutral-100" />
                <div className="h-6 w-5/6 rounded bg-neutral-100" />
                <div className="h-4 w-full rounded bg-neutral-100" />
                <div className="h-4 w-2/3 rounded bg-neutral-100" />
              </div>
            </div>
          ) : article ? (
            <article className="group overflow-hidden rounded-xl border border-neutral-200 bg-white shadow-sm transition hover:border-brand-300">
              <Link
                href={`/articles/${article.slug}`}
                className="relative block overflow-hidden border-b border-neutral-100"
              >
                <CoverImage
                  src={
                    article.cover_image_srcset?.["1600w"] ??
                    article.cover_image_url
                  }
                  alt={article.cover_image_alt || article.title}
                  blurDataURL={article.cover_image_blur}
                  aspect="16/9"
                  priority
                  hoverZoom
                  categorySlug={article.category_slug}
                  sizes="(max-width: 1024px) 100vw, 50vw"
                />
                {article.cover_image_url && (
                  <div
                    aria-hidden="true"
                    className="pointer-events-none absolute inset-x-0 bottom-0 h-16 bg-gradient-to-t from-brand-900/50 via-brand-900/15 to-transparent"
                  />
                )}
              </Link>

              <div className="space-y-4 p-6">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="rounded-full bg-brand-600 px-2.5 py-0.5 font-medium text-white">
                    Featured
                  </span>
                  {article.category_name && article.category_slug && (
                    <Link
                      href={`/articles?category=${encodeURIComponent(article.category_slug)}`}
                      className="rounded-full border border-neutral-200 bg-neutral-50 px-2.5 py-0.5 text-neutral-600 transition hover:border-brand-200 hover:text-brand-600"
                    >
                      {article.category_name}
                    </Link>
                  )}
                  <span className="inline-flex items-center gap-1 text-neutral-500">
                    <Clock className="h-3.5 w-3.5" />
                    {article.read_time_minutes} min read
                  </span>
                </div>

                <Link href={`/articles/${article.slug}`} className="block">
                  <h2 className="text-xl font-semibold tracking-tight text-neutral-900 transition-colors group-hover:text-brand-600 sm:text-2xl">
                    {article.title}
                  </h2>
                </Link>

                <p className="line-clamp-3 text-sm leading-relaxed text-neutral-600">
                  {article.summary || article.subtitle}
                </p>

                <div className="flex items-center justify-between border-t border-neutral-100 pt-4 text-xs">
                  <span className="font-medium text-neutral-600">
                    By {article.author_name}
                  </span>
                  <Link
                    href={`/articles/${article.slug}`}
                    className="inline-flex items-center gap-1 font-medium text-brand-600 hover:text-brand-700"
                  >
                    Read article
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </div>
            </article>
          ) : (
            <div className="rounded-xl border border-neutral-200 bg-neutral-50/60 p-10 text-center text-sm text-neutral-500">
              No featured article published yet.
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
