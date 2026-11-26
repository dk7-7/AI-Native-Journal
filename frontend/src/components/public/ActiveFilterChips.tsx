"use client";

import React from "react";
import { X } from "lucide-react";

interface ActiveFilterChipsProps {
  q: string;
  category: string;
  categoryLabel?: string;
  tags: string[];
  datePreset: string;
  onRemoveQ: () => void;
  onRemoveCategory: () => void;
  onRemoveTag: (tag: string) => void;
  onRemoveDatePreset: () => void;
  onClearAll: () => void;
}

const DATE_LABELS: Record<string, string> = {
  week: "Past week",
  month: "Past month",
  year: "Past year",
};

export function ActiveFilterChips({
  q,
  category,
  categoryLabel,
  tags,
  datePreset,
  onRemoveQ,
  onRemoveCategory,
  onRemoveTag,
  onRemoveDatePreset,
  onClearAll,
}: ActiveFilterChipsProps) {
  const hasAny =
    Boolean(q) || Boolean(category) || tags.length > 0 || (datePreset && datePreset !== "any");

  if (!hasAny) {
    return null;
  }

  return (
    <div className="flex flex-wrap items-center gap-2">
      {q && (
        <button
          type="button"
          onClick={onRemoveQ}
          className="inline-flex items-center gap-1.5 rounded-full border border-brand-200 bg-brand-50 px-3 py-1 text-xs font-medium text-brand-700 hover:bg-brand-100"
        >
          Search: &ldquo;{q}&rdquo;
          <X className="h-3 w-3" />
        </button>
      )}

      {category && (
        <button
          type="button"
          onClick={onRemoveCategory}
          className="inline-flex items-center gap-1.5 rounded-full border border-brand-200 bg-brand-50 px-3 py-1 text-xs font-medium text-brand-700 hover:bg-brand-100"
        >
          Category: {categoryLabel || category}
          <X className="h-3 w-3" />
        </button>
      )}

      {tags.map((tag) => (
        <button
          key={tag}
          type="button"
          onClick={() => onRemoveTag(tag)}
          className="inline-flex items-center gap-1.5 rounded-full border border-neutral-200 bg-neutral-50 px-3 py-1 text-xs font-medium text-neutral-700 hover:border-brand-200 hover:text-brand-700"
        >
          #{tag}
          <X className="h-3 w-3" />
        </button>
      ))}

      {datePreset && datePreset !== "any" && (
        <button
          type="button"
          onClick={onRemoveDatePreset}
          className="inline-flex items-center gap-1.5 rounded-full border border-neutral-200 bg-neutral-50 px-3 py-1 text-xs font-medium text-neutral-700 hover:border-brand-200 hover:text-brand-700"
        >
          {DATE_LABELS[datePreset] || datePreset}
          <X className="h-3 w-3" />
        </button>
      )}

      <button
        type="button"
        onClick={onClearAll}
        className="ml-1 text-xs font-medium text-neutral-500 underline-offset-4 hover:text-brand-600 hover:underline"
      >
        Clear all
      </button>
    </div>
  );
}
