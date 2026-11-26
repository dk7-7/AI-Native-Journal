"use client";

import React, { useState, useEffect, useRef } from "react";
import Link from "next/link";
import { Search, X, ArrowUpRight } from "lucide-react";
import { publicApi } from "@/lib/api-client";
import type { PublicArticleCard } from "@/types/public";

interface SearchBarProps {
  value: string;
  onChange: (val: string) => void;
  onSubmit: (val: string) => void;
  placeholder?: string;
}

export function SearchBar({
  value,
  onChange,
  onSubmit,
  placeholder = "Search articles by topic, question, or keyword...",
}: SearchBarProps) {
  const [suggestions, setSuggestions] = useState<PublicArticleCard[]>([]);
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const trimmed = value.trim();
    if (trimmed.length < 2) {
      setSuggestions([]);
      return;
    }

    const timer = setTimeout(async () => {
      try {
        const res = await publicApi.search(trimmed, 1, 5);
        setSuggestions(res.items || []);
      } catch {
        setSuggestions([]);
      }
    }, 250);

    return () => clearTimeout(timer);
  }, [value]);

  useEffect(() => {
    function handleOutside(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  function handleFormSubmit(e: React.FormEvent) {
    e.preventDefault();
    setOpen(false);
    onSubmit(value.trim());
  }

  return (
    <div ref={containerRef} className="relative w-full">
      <form onSubmit={handleFormSubmit} className="flex items-center gap-2">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-neutral-400" />
          <input
            type="text"
            value={value}
            onFocus={() => setOpen(true)}
            onChange={(e) => {
              onChange(e.target.value);
              setOpen(true);
            }}
            placeholder={placeholder}
            className="w-full rounded-xl border border-neutral-200 bg-white py-2.5 pl-10 pr-9 text-sm text-neutral-900 placeholder:text-neutral-400 focus:border-brand-600 focus:outline-none"
          />
          {value && (
            <button
              type="button"
              onClick={() => {
                onChange("");
                setSuggestions([]);
                onSubmit("");
              }}
              aria-label="Clear search"
              className="absolute right-3 top-1/2 -translate-y-1/2 text-neutral-400 hover:text-neutral-600"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
        <button
          type="submit"
          className="rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-medium text-white shadow-xs transition-colors hover:bg-brand-700"
        >
          Search
        </button>
      </form>

      {open && suggestions.length > 0 && (
        <div className="absolute left-0 right-0 z-30 mt-2 overflow-hidden rounded-2xl border border-neutral-200 bg-white shadow-lg">
          <div className="border-b border-neutral-100 px-4 py-2 text-[11px] font-medium uppercase tracking-wider text-neutral-400">
            Matching Articles
          </div>
          <ul className="divide-y divide-neutral-100">
            {suggestions.map((item) => (
              <li key={item.id}>
                <Link
                  href={`/articles/${item.slug}`}
                  onClick={() => setOpen(false)}
                  className="flex items-center justify-between gap-3 px-4 py-2.5 text-sm hover:bg-brand-50/50"
                >
                  <div className="min-w-0">
                    <p className="truncate font-medium text-neutral-900">
                      {item.title}
                    </p>
                    {item.category_name && (
                      <p className="text-xs text-neutral-500">{item.category_name}</p>
                    )}
                  </div>
                  <ArrowUpRight className="h-4 w-4 shrink-0 text-neutral-400" />
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
