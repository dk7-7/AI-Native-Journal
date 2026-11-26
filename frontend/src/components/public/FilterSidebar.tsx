"use client";

import React, { useEffect, useState, useMemo } from "react";
import { X, Search, Check } from "lucide-react";
import type { PublicCategory, PublicTag } from "@/types/public";
import { ScrollFade } from "@/components/ui/ScrollFade";

interface FilterSidebarProps {
  categories: PublicCategory[];
  tags: PublicTag[];
  selectedCategory: string;
  selectedTags: string[];
  datePreset: string;
  onCategoryChange: (slug: string) => void;
  onToggleTag: (tag: string) => void;
  onDatePresetChange: (preset: string) => void;
  onClearAll: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

const DATE_PRESETS = [
  { value: "any", label: "Any time" },
  { value: "week", label: "Past week" },
  { value: "month", label: "Past month" },
  { value: "year", label: "Past year" },
];

function FilterContent({
  categories,
  tags,
  selectedCategory,
  selectedTags,
  datePreset,
  onCategoryChange,
  onToggleTag,
  onDatePresetChange,
  onClearAll,
}: Omit<FilterSidebarProps, "mobileOpen" | "onCloseMobile">) {
  const [tagSearch, setTagSearch] = useState("");

  const filteredTags = useMemo(() => {
    const q = tagSearch.trim().toLowerCase();
    if (!q) return tags;
    return tags.filter((t) => t.tag.toLowerCase().includes(q));
  }, [tags, tagSearch]);

  const hasFilters =
    Boolean(selectedCategory) ||
    selectedTags.length > 0 ||
    (datePreset && datePreset !== "any");

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-neutral-500">
          Filters
        </h2>
        {hasFilters && (
          <button
            type="button"
            onClick={onClearAll}
            className="text-xs font-medium text-brand-600 hover:text-brand-700"
          >
            Clear all
          </button>
        )}
      </div>

      {/* Category */}
      <div className="space-y-2.5">
        <h3 className="text-sm font-semibold text-neutral-900">Category</h3>
        <div className="space-y-1">
          <button
            type="button"
            onClick={() => onCategoryChange("")}
            className={`flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs font-medium transition ${
              selectedCategory === ""
                ? "bg-brand-50 text-brand-700 border border-brand-200"
                : "text-neutral-600 hover:bg-neutral-50"
            }`}
          >
            <span>All categories</span>
          </button>
          {categories.map((cat) => {
            const active = selectedCategory === cat.slug;
            return (
              <button
                key={cat.id}
                type="button"
                onClick={() => onCategoryChange(active ? "" : cat.slug)}
                className={`flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs font-medium transition ${
                  active
                    ? "bg-brand-50 text-brand-700 border border-brand-200"
                    : "text-neutral-600 hover:bg-neutral-50"
                }`}
              >
                <span className="truncate pr-2">{cat.name}</span>
                <span className="text-[11px] text-neutral-400">
                  {cat.article_count}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Date Range */}
      <div className="space-y-2.5 border-t border-neutral-100 pt-5">
        <h3 className="text-sm font-semibold text-neutral-900">Date Range</h3>
        <div className="space-y-1">
          {DATE_PRESETS.map((preset) => {
            const active = (datePreset || "any") === preset.value;
            return (
              <button
                key={preset.value}
                type="button"
                onClick={() => onDatePresetChange(preset.value)}
                className={`flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs font-medium transition ${
                  active
                    ? "bg-brand-50 text-brand-700 border border-brand-200"
                    : "text-neutral-600 hover:bg-neutral-50"
                }`}
              >
                <span>{preset.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Tags (multi-select with search) */}
      <div className="space-y-2.5 border-t border-neutral-100 pt-5">
        <h3 className="text-sm font-semibold text-neutral-900">Tags</h3>
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-neutral-400" />
          <input
            type="text"
            value={tagSearch}
            onChange={(e) => setTagSearch(e.target.value)}
            placeholder="Filter tags..."
            className="w-full rounded-xl border border-neutral-200 bg-white py-1.5 pl-8 pr-3 text-xs text-neutral-900 placeholder:text-neutral-400 focus:border-brand-600 focus:outline-none"
          />
        </div>

        <div className="max-h-52 space-y-1 overflow-y-auto pr-1">
          {filteredTags.length === 0 ? (
            <p className="py-2 text-xs text-neutral-400">No matching tags</p>
          ) : (
            filteredTags.map((t) => {
              const checked = selectedTags.includes(t.tag);
              return (
                <button
                  key={t.tag}
                  type="button"
                  role="checkbox"
                  aria-checked={checked}
                  onClick={() => onToggleTag(t.tag)}
                  className={`flex w-full items-center justify-between rounded-xl px-2.5 py-1.5 text-left text-xs transition ${
                    checked
                      ? "bg-brand-50 font-medium text-brand-700"
                      : "text-neutral-600 hover:bg-neutral-50"
                  }`}
                >
                  <span className="flex items-center gap-2 truncate">
                    <span
                      className={`flex h-4 w-4 shrink-0 items-center justify-center rounded border ${
                        checked
                          ? "border-brand-600 bg-brand-600 text-white"
                          : "border-neutral-300 bg-white"
                      }`}
                    >
                      {checked && <Check className="h-3 w-3" />}
                    </span>
                    <span className="truncate">#{t.tag}</span>
                  </span>
                  <span className="text-[11px] text-neutral-400">
                    {t.article_count}
                  </span>
                </button>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}

export function FilterSidebar(props: FilterSidebarProps) {
  useEffect(() => {
    if (!props.mobileOpen) return;
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") props.onCloseMobile();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [props.mobileOpen, props.onCloseMobile]);

  return (
    <>
      {/* Desktop sidebar with independent hidden scroll & edge fades */}
      <aside className="hidden lg:block lg:h-full lg:min-h-0 lg:w-64 lg:shrink-0">
        <ScrollFade
          ariaLabel="Filters"
          containerClassName="h-full overflow-hidden rounded-2xl border border-neutral-200 bg-white"
          className="p-5"
        >
          <FilterContent {...props} />
        </ScrollFade>
      </aside>

      {/* Mobile drawer */}
      {props.mobileOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Filter Articles"
          className="fixed inset-0 z-50 flex lg:hidden"
          onClick={props.onCloseMobile}
        >
          <div className="fixed inset-0 bg-neutral-900/40 backdrop-blur-xs" />
          <div
            className="relative ml-auto flex h-full w-80 max-w-[85vw] flex-col overflow-y-auto bg-white p-6 shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-4 flex items-center justify-between border-b border-neutral-100 pb-3">
              <span className="text-sm font-semibold text-neutral-900">
                Filter Articles
              </span>
              <button
                type="button"
                onClick={props.onCloseMobile}
                aria-label="Close filters"
                className="rounded-lg p-1.5 text-neutral-400 hover:bg-neutral-100 hover:text-neutral-600"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <FilterContent {...props} />
          </div>
        </div>
      )}
    </>
  );
}
