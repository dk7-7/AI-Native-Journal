"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Clock, Search, Sparkles } from "lucide-react";
import type { PublicArticleCard } from "@/types/public";

export function HeroFeatured({ article }: { article?: PublicArticleCard | null }) {
  const [query, setQuery] = useState("");
  const router = useRouter();

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) {
      router.push("/articles");
      return;
    }
    router.push(`/articles?q=${encodeURIComponent(query.trim())}`);
  };

  return (
    <section className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
      <div className="lg:col-span-8 rounded-2xl border border-neutral-200 bg-white overflow-hidden flex flex-col">
        {article ? (
          <>
            {article.cover_image_url && (
              <Link
                href={`/articles/${article.slug}`}
                className="block h-64 sm:h-72 overflow-hidden border-b border-neutral-100 bg-neutral-100"
              >
                <img
                  src={article.cover_image_url}
                  alt={article.cover_image_alt || article.title}
                  className="w-full h-full object-cover hover:scale-[1.02] transition-transform duration-300"
                />
              </Link>
            )}
            <div className="p-6 flex-1 flex flex-col justify-between space-y-4">
              <div className="space-y-3">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="px-2.5 py-0.5 rounded-full bg-brand-600 text-white font-medium">
                    Featured
                  </span>
                  {article.category_name && article.category_slug && (
                    <Link
                      href={`/articles?category=${encodeURIComponent(article.category_slug)}`}
                      className="px-2.5 py-0.5 rounded-full border border-neutral-200 bg-neutral-50 text-neutral-600 hover:border-brand-200 hover:text-brand-600 transition"
                    >
                      {article.category_name}
                    </Link>
                  )}
                  <span className="flex items-center gap-1 text-neutral-400">
                    <Clock className="w-3.5 h-3.5" />
                    {article.read_time_minutes} min read
                  </span>
                </div>

                <Link href={`/articles/${article.slug}`} className="block group">
                  <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-neutral-900 group-hover:text-brand-600 transition-colors">
                    {article.title}
                  </h1>
                </Link>

                <p className="text-sm text-neutral-500 leading-relaxed line-clamp-3">
                  {article.summary || article.subtitle}
                </p>
              </div>

              <div className="pt-4 border-t border-neutral-100 flex items-center justify-between text-xs">
                <span className="text-neutral-400">By {article.author_name}</span>
                <Link
                  href={`/articles/${article.slug}`}
                  className="font-medium text-brand-600 hover:text-brand-700 inline-flex items-center gap-1"
                >
                  Read article <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>
            </div>
          </>
        ) : (
          <div className="p-10 text-center text-sm text-neutral-400">
            No published articles available yet.
          </div>
        )}
      </div>

      <div className="lg:col-span-4 rounded-2xl border border-neutral-200 bg-neutral-50/70 p-6 flex flex-col justify-between space-y-6">
        <div className="space-y-3">
          <div className="inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-full bg-brand-50 text-brand-600 border border-brand-200">
            <Sparkles className="w-3.5 h-3.5" /> AI-Native Publication
          </div>
          <h2 className="text-2xl font-semibold text-neutral-900 leading-snug">
            Human-reviewed knowledge, searchable by meaning.
          </h2>
          <p className="text-sm text-neutral-500 leading-relaxed">
            Every article is drafted with structured AI assistance, verified by human editors, and indexed for semantic search.
          </p>
        </div>

        <form onSubmit={handleSearch} className="space-y-3">
          <label className="block text-xs font-medium text-neutral-600">
            Semantic Library Search
          </label>
          <div className="relative">
            <Search className="w-4 h-4 text-neutral-400 absolute left-3.5 top-3" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder='Try "how do plants get energy"...'
              className="w-full pl-10 pr-3.5 py-2.5 rounded-xl border border-neutral-200 bg-white text-sm focus:outline-none focus:ring-2 focus:ring-brand-600/20 focus:border-brand-600 transition"
            />
          </div>
          <button
            type="submit"
            className="w-full py-2.5 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-sm font-medium transition"
          >
            Search Articles
          </button>
          <Link
            href="/register"
            className="block w-full text-center py-2.5 rounded-xl border border-neutral-200 bg-white hover:border-brand-300 hover:text-brand-600 text-neutral-700 text-sm font-medium transition"
          >
            Start writing
          </Link>
          <div className="flex flex-wrap gap-2 pt-1 text-[11px] text-neutral-400">
            <span>Try:</span>
            {["how do plants get energy", "editorial workflow", "AI safety"].map((hint) => (
              <button
                key={hint}
                type="button"
                onClick={() => router.push(`/articles?q=${encodeURIComponent(hint)}`)}
                className="text-neutral-600 hover:text-brand-600 underline decoration-neutral-300"
              >
                {hint}
              </button>
            ))}
          </div>
        </form>
      </div>
    </section>
  );
}
