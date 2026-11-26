"use client";

import React from "react";
import { FileSearch } from "lucide-react";
import type { PublicCategory } from "@/types/public";

interface EmptyStateProps {
  categories?: PublicCategory[];
  onClearFilters: () => void;
  onSelectCategory?: (slug: string) => void;
}

export function EmptyState({
  categories = [],
  onClearFilters,
  onSelectCategory,
}: EmptyStateProps) {
  return (
    <div className="rounded-2xl border border-neutral-200 bg-white px-6 py-14 text-center">
      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl border border-brand-200 bg-brand-50 text-brand-600">
        <FileSearch className="h-6 w-6" />
      </div>
      <h3 className="mt-4 text-base font-semibold text-neutral-900">
        No articles match your filters
      </h3>
      <p className="mx-auto mt-1.5 max-w-md text-sm text-neutral-500">
        Try adjusting your search query, removing a tag, or clearing your active
        filters to see all published articles.
      </p>

      <div className="mt-6">
        <button
          type="button"
          onClick={onClearFilters}
          className="rounded-xl bg-brand-600 px-4 py-2 text-sm font-medium text-white shadow-xs transition-colors hover:bg-brand-700"
        >
          Clear all filters
        </button>
      </div>

      {categories.length > 0 && onSelectCategory && (
        <div className="mt-8 border-t border-neutral-100 pt-6">
          <p className="text-xs font-medium uppercase tracking-wider text-neutral-400">
            Suggested Topics
          </p>
          <div className="mt-3 flex flex-wrap justify-center gap-2">
            {categories.slice(0, 5).map((cat) => (
              <button
                key={cat.id}
                type="button"
                onClick={() => onSelectCategory(cat.slug)}
                className="rounded-full border border-neutral-200 bg-neutral-50 px-3 py-1 text-xs font-medium text-neutral-700 transition hover:border-brand-300 hover:bg-brand-50 hover:text-brand-700"
              >
                {cat.name}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
