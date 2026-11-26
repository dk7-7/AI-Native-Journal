"use client";

import React, { useState, useEffect, useRef, useTransition } from "react";
import { useRouter } from "next/navigation";
import { SlidersHorizontal, LayoutGrid, List } from "lucide-react";
import type { PublicArticleCard, PublicCategory, PublicTag } from "@/types/public";
import { SearchBar } from "@/components/public/SearchBar";
import { FilterSidebar } from "@/components/public/FilterSidebar";
import { ActiveFilterChips } from "@/components/public/ActiveFilterChips";
import { ArticleGrid } from "@/components/public/ArticleGrid";
import { Pagination } from "@/components/public/Pagination";
import { EmptyState } from "@/components/public/EmptyState";

interface ArticlesBrowserClientProps {
  initialItems: PublicArticleCard[];
  total: number;
  page: number;
  size: number;
  categories: PublicCategory[];
  tags: PublicTag[];
  initialQuery: string;
  initialCategory: string;
  initialTags: string[];
  initialSort: string;
  initialDatePreset: string;
  basePath?: string;
}

export function ArticlesBrowserClient({
  initialItems,
  total,
  page,
  size,
  categories,
  tags,
  initialQuery,
  initialCategory,
  initialTags,
  initialSort,
  initialDatePreset,
  basePath = "/articles",
}: ArticlesBrowserClientProps) {
  const router = useRouter();
  const [isPending, startTransition] = useTransition();

  const [queryInput, setQueryInput] = useState(initialQuery);
  const [viewMode, setViewMode] = useState<"grid" | "list">("grid");
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);
  const resultsScrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setQueryInput(initialQuery);
  }, [initialQuery]);

  // Prevent outer html/body scroll while on this page; restore on unmount
  useEffect(() => {
    document.documentElement.classList.add("no-page-scroll");
    document.body.classList.add("no-page-scroll");
    return () => {
      document.documentElement.classList.remove("no-page-scroll");
      document.body.classList.remove("no-page-scroll");
    };
  }, []);

  // Reset results scroll position when filters, search, sort, or page change
  const tagsKey = initialTags.join(",");
  useEffect(() => {
    resultsScrollRef.current?.scrollTo({ top: 0 });
  }, [initialQuery, initialCategory, tagsKey, initialDatePreset, initialSort, page]);

  function navigateWithParams(overrides: {
    q?: string;
    category?: string;
    tags?: string[];
    from?: string;
    sort?: string;
    page?: number;
  }) {
    const nextQ = overrides.q !== undefined ? overrides.q : initialQuery;
    const nextCat =
      overrides.category !== undefined ? overrides.category : initialCategory;
    const nextTags =
      overrides.tags !== undefined ? overrides.tags : initialTags;
    const nextFrom =
      overrides.from !== undefined ? overrides.from : initialDatePreset;
    let nextSort = overrides.sort !== undefined ? overrides.sort : initialSort;
    const nextPage = overrides.page !== undefined ? overrides.page : 1;

    if (!nextQ && nextSort === "relevant") {
      nextSort = "newest";
    }

    const params = new URLSearchParams();
    if (nextQ) params.set("q", nextQ);
    if (nextCat) params.set("category", nextCat);
    if (nextTags.length > 0) params.set("tag", nextTags.join(","));
    if (nextFrom && nextFrom !== "any") params.set("from", nextFrom);
    if (nextSort && nextSort !== "newest") params.set("sort", nextSort);
    if (nextPage > 1) params.set("page", String(nextPage));

    const qs = params.toString();
    startTransition(() => {
      router.push(qs ? `${basePath}?${qs}` : basePath);
    });
  }

  function handleToggleTag(tag: string) {
    const exists = initialTags.includes(tag);
    const nextTags = exists
      ? initialTags.filter((t) => t !== tag)
      : [...initialTags, tag];
    navigateWithParams({ tags: nextTags, page: 1 });
  }

  function handleClearAll() {
    setQueryInput("");
    navigateWithParams({
      q: "",
      category: "",
      tags: [],
      from: "any",
      sort: "newest",
      page: 1,
    });
  }

  const activeCategoryObj = categories.find((c) => c.slug === initialCategory);

  return (
    <div className="flex h-[calc(100dvh-65px)] flex-col overflow-hidden">
      {/* Fixed All Articles header & Search bar below top navbar */}
      <div className="shrink-0 border-b border-neutral-200 bg-white/95 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-3.5 sm:flex-row sm:items-center sm:justify-between sm:gap-4 sm:px-6 sm:py-5">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-neutral-900 sm:text-3xl">
              All Articles
            </h1>
            <p className="mt-0.5 text-xs text-neutral-500 sm:mt-1 sm:text-sm">
              {total} {total === 1 ? "published article" : "published articles"} in
              the library
            </p>
          </div>

          <div className="w-full sm:max-w-md">
            <SearchBar
              value={queryInput}
              onChange={setQueryInput}
              onSubmit={(val) =>
                navigateWithParams({
                  q: val,
                  sort: val ? "relevant" : "newest",
                  page: 1,
                })
              }
            />
          </div>
        </div>
      </div>

      {/* Content area: two-column fixed-height grid on desktop, single scrollable results column on mobile */}
      <div className="mx-auto flex min-h-0 w-full max-w-6xl flex-1 flex-col px-4 py-4 sm:px-6 sm:py-6 lg:grid lg:grid-cols-[16rem_1fr] lg:gap-x-8">
        <FilterSidebar
          categories={categories}
          tags={tags}
          selectedCategory={initialCategory}
          selectedTags={initialTags}
          datePreset={initialDatePreset}
          onCategoryChange={(slug) =>
            navigateWithParams({ category: slug, page: 1 })
          }
          onToggleTag={handleToggleTag}
          onDatePresetChange={(preset) =>
            navigateWithParams({ from: preset, page: 1 })
          }
          onClearAll={handleClearAll}
          mobileOpen={mobileFiltersOpen}
          onCloseMobile={() => setMobileFiltersOpen(false)}
        />

        <div className="flex min-h-0 flex-1 flex-col">
          {/* Pinned toolbar row: Filters button (mobile) + Sort + Grid/List toggle */}
          <div className="flex shrink-0 flex-wrap items-center justify-between gap-3 pb-4">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setMobileFiltersOpen(true)}
                className="inline-flex items-center gap-2 rounded-xl border border-neutral-200 bg-white px-3.5 py-2 text-xs font-medium text-neutral-700 hover:border-brand-300 lg:hidden"
              >
                <SlidersHorizontal className="h-3.5 w-3.5 text-brand-600" />
                Filters
              </button>
            </div>

            <div className="ml-auto flex items-center gap-2.5">
              <label htmlFor="sort-select" className="text-xs text-neutral-500">
                Sort
              </label>
              <select
                id="sort-select"
                value={initialSort}
                onChange={(e) =>
                  navigateWithParams({ sort: e.target.value, page: 1 })
                }
                className="rounded-xl border border-neutral-200 bg-white px-3 py-1.5 text-xs font-medium text-neutral-700 focus:border-brand-600 focus:outline-none"
              >
                <option value="newest">Newest</option>
                <option value="oldest">Oldest</option>
                <option value="popular">Most popular</option>
                {initialQuery && (
                  <option value="relevant">Most relevant</option>
                )}
              </select>

              <div className="inline-flex rounded-xl border border-neutral-200 bg-white p-0.5">
                <button
                  type="button"
                  onClick={() => setViewMode("grid")}
                  aria-label="Grid view"
                  className={`rounded-lg p-1.5 transition ${
                    viewMode === "grid"
                      ? "bg-brand-50 text-brand-600"
                      : "text-neutral-400 hover:text-neutral-600"
                  }`}
                >
                  <LayoutGrid className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => setViewMode("list")}
                  aria-label="List view"
                  className={`rounded-lg p-1.5 transition ${
                    viewMode === "list"
                      ? "bg-brand-50 text-brand-600"
                      : "text-neutral-400 hover:text-neutral-600"
                  }`}
                >
                  <List className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </div>

          {/* Scrollable results region with hidden scrollbar */}
          <div
            ref={resultsScrollRef}
            tabIndex={0}
            role="region"
            aria-label="Article results"
            className="scroll-hidden min-h-0 flex-1 space-y-6 overflow-y-auto overscroll-contain pb-6"
          >
            <ActiveFilterChips
              q={initialQuery}
              category={initialCategory}
              categoryLabel={activeCategoryObj?.name}
              tags={initialTags}
              datePreset={initialDatePreset}
              onRemoveQ={() => {
                setQueryInput("");
                navigateWithParams({ q: "", sort: "newest", page: 1 });
              }}
              onRemoveCategory={() =>
                navigateWithParams({ category: "", page: 1 })
              }
              onRemoveTag={handleToggleTag}
              onRemoveDatePreset={() =>
                navigateWithParams({ from: "any", page: 1 })
              }
              onClearAll={handleClearAll}
            />

            {/* Results or Empty State */}
            {!isPending && initialItems.length === 0 ? (
              <EmptyState
                categories={categories}
                onClearFilters={handleClearAll}
                onSelectCategory={(slug) =>
                  navigateWithParams({ category: slug, page: 1 })
                }
              />
            ) : (
              <ArticleGrid
                articles={initialItems}
                loading={isPending}
                viewMode={viewMode}
              />
            )}

            <Pagination
              page={page}
              total={total}
              pageSize={size}
              onPageChange={(nextPage) =>
                navigateWithParams({ page: nextPage })
              }
            />
          </div>
        </div>
      </div>
    </div>
  );
}
