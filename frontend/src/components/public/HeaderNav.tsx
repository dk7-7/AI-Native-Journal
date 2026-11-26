"use client";

import React, { useState, useEffect, useRef } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Search,
  X,
  LogOut,
  Menu,
  ArrowUpRight,
  Loader2,
} from "lucide-react";
import { useAuth } from "@/lib/auth";
import { publicApi } from "@/lib/api-client";
import { BrandLogo } from "@/components/ui/BrandLogo";
import { NotificationBell } from "@/components/notifications/NotificationBell";
import type { PublicArticleCard } from "@/types/public";

export function HeaderNav() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, loading, logout } = useAuth();

  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [suggestions, setSuggestions] = useState<PublicArticleCard[]>([]);
  const [searching, setSearching] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const searchInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (searchOpen) {
      setTimeout(() => searchInputRef.current?.focus(), 40);
    } else {
      setSearchQuery("");
      setSuggestions([]);
    }
  }, [searchOpen]);

  useEffect(() => {
    if (!searchOpen) return;
    const trimmed = searchQuery.trim();
    if (trimmed.length < 2) {
      setSuggestions([]);
      setSearching(false);
      return;
    }

    setSearching(true);
    const timer = setTimeout(async () => {
      try {
        const res = await publicApi.search(trimmed, 1, 6);
        setSuggestions(res.items || []);
      } catch {
        setSuggestions([]);
      } finally {
        setSearching(false);
      }
    }, 220);

    return () => clearTimeout(timer);
  }, [searchQuery, searchOpen]);

  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        setSearchOpen(false);
        setMobileOpen(false);
      }
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setSearchOpen((prev) => !prev);
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  function handleSearchSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = searchQuery.trim();
    setSearchOpen(false);
    if (trimmed) {
      router.push(`/articles?q=${encodeURIComponent(trimmed)}`);
    } else {
      router.push("/articles");
    }
  }

  const initials = user?.full_name
    ? user.full_name
      .split(" ")
      .map((n) => n[0])
      .join("")
      .toUpperCase()
      .slice(0, 2)
    : user?.email?.[0]?.toUpperCase() || "U";

  return (
    <>
      <header className="sticky top-0 z-40 border-b border-neutral-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-8">
            <Link
              href="/"
              className="flex items-center gap-2.5 text-neutral-900 transition-opacity hover:opacity-85"
            >
              <BrandLogo className="h-8 w-8" />
              <span className="text-base font-semibold tracking-tight">
                AI-Native Journal
              </span>
            </Link>

            <nav aria-label="Primary navigation" className="hidden items-center gap-6 sm:flex">
              <Link
                href="/"
                className={`text-sm font-medium transition-colors ${pathname === "/"
                  ? "text-brand-600"
                  : "text-neutral-600 hover:text-neutral-900"
                  }`}
              >
                Home
              </Link>
              <Link
                href="/articles"
                className={`text-sm font-medium transition-colors ${pathname.startsWith("/articles")
                  ? "text-brand-600"
                  : "text-neutral-600 hover:text-neutral-900"
                  }`}
              >
                Articles
              </Link>
              {!loading && user && (
                <Link
                  href="/dashboard"
                  className={`text-sm font-medium transition-colors ${pathname.startsWith("/dashboard")
                    ? "text-brand-600"
                    : "text-neutral-600 hover:text-neutral-900"
                    }`}
                >
                  Dashboard
                </Link>
              )}
            </nav>
          </div>

          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => setSearchOpen(true)}
              aria-label="Open command search"
              className="flex h-9 items-center justify-between gap-3 rounded-xl border border-neutral-200 bg-neutral-50/70 px-3 text-sm text-neutral-500 transition-colors hover:border-brand-300 hover:bg-white hover:text-neutral-700 sm:w-56 md:w-64"
            >
              <span className="flex items-center gap-2 truncate">
                <Search className="h-4 w-4 shrink-0 text-neutral-400" />
                <span className="hidden sm:inline truncate">
                  Search articles...
                </span>
              </span>
              <kbd className="hidden sm:inline-flex items-center gap-0.5 rounded-md border border-neutral-200 bg-white px-1.5 py-0.5 font-sans text-[11px] font-medium text-neutral-500">
                Ctrl K
              </kbd>
            </button>

            {!loading && !user && (
              <div className="hidden sm:flex items-center gap-2">
                <Link
                  href="/login"
                  className="rounded-xl border border-neutral-200 bg-white px-3.5 py-2 text-sm font-medium text-neutral-700 transition-colors hover:border-neutral-300 hover:bg-neutral-50"
                >
                  Sign in
                </Link>
                <Link
                  href="/register"
                  className="rounded-xl bg-brand-600 px-3.5 py-2 text-sm font-medium text-white shadow-xs transition-colors hover:bg-brand-600"
                >
                  Register
                </Link>
              </div>
            )}

            {!loading && user && (
              <div className="hidden sm:flex items-center gap-2">
                <NotificationBell />
                <Link
                  href="/dashboard"
                  className="flex items-center gap-2 rounded-xl border border-neutral-200 bg-white py-1.5 pl-1.5 pr-3 text-sm font-medium text-neutral-800 transition-colors hover:border-brand-300"
                >
                  <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-600 text-xs font-semibold text-white">
                    {initials}
                  </span>
                  <span className="max-w-[140px] truncate">
                    {user.full_name || user.email}
                  </span>
                </Link>
                <button
                  type="button"
                  onClick={() => logout()}
                  aria-label="Logout"
                  className="inline-flex h-9 items-center gap-1.5 rounded-xl border border-neutral-200 bg-white px-3 text-xs font-medium text-neutral-600 transition-colors hover:border-brand-300 hover:bg-brand-50 hover:text-brand-700"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  <span>Logout</span>
                </button>
              </div>
            )}

            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open menu"
              aria-expanded={mobileOpen}
              className="flex h-9 w-9 items-center justify-center rounded-xl border border-neutral-200 bg-white text-neutral-700 hover:border-brand-300 sm:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>
          </div>
        </div>
      </header>

      {/* Mobile slide-over drawer */}
      {mobileOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Mobile navigation"
          className="fixed inset-0 z-50 flex sm:hidden"
          onClick={() => setMobileOpen(false)}
        >
          <div className="fixed inset-0 bg-neutral-900/40 backdrop-blur-xs" />
          <div
            className="relative ml-auto flex h-full w-72 max-w-[85vw] flex-col bg-white p-5 shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-neutral-100 pb-4">
              <span className="text-sm font-semibold text-neutral-900">
                Navigation
              </span>
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                aria-label="Close menu"
                className="flex h-9 w-9 items-center justify-center rounded-lg text-neutral-500 hover:bg-neutral-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <nav className="mt-4 flex flex-col gap-1">
              <Link
                href="/"
                onClick={() => setMobileOpen(false)}
                className={`rounded-xl px-3 py-2.5 text-sm font-medium ${pathname === "/"
                  ? "bg-brand-50 text-brand-600"
                  : "text-neutral-700 hover:bg-neutral-50"
                  }`}
              >
                Home
              </Link>
              <Link
                href="/articles"
                onClick={() => setMobileOpen(false)}
                className={`rounded-xl px-3 py-2.5 text-sm font-medium ${pathname.startsWith("/articles")
                  ? "bg-brand-50 text-brand-600"
                  : "text-neutral-700 hover:bg-neutral-50"
                  }`}
              >
                Articles
              </Link>
              {!loading && user && (
                <Link
                  href="/dashboard"
                  onClick={() => setMobileOpen(false)}
                  className="rounded-xl px-3 py-2.5 text-sm font-medium text-neutral-700 hover:bg-neutral-50"
                >
                  Dashboard
                </Link>
              )}
            </nav>

            {!loading && user && (
              <div className="mt-6 border-t border-neutral-100 pt-5">
                <button
                  type="button"
                  onClick={() => {
                    setMobileOpen(false);
                    logout();
                  }}
                  className="flex w-full items-center justify-center gap-2 rounded-xl border border-neutral-200 px-4 py-2.5 text-sm font-medium text-neutral-700"
                >
                  <LogOut className="h-4 w-4" />
                  Logout
                </button>
              </div>
            )}

            {!loading && !user && (
              <div className="mt-6 flex flex-col gap-2 border-t border-neutral-100 pt-5">
                <Link
                  href="/login"
                  onClick={() => setMobileOpen(false)}
                  className="rounded-xl border border-neutral-200 px-4 py-2.5 text-center text-sm font-medium text-neutral-700"
                >
                  Sign in
                </Link>
                <Link
                  href="/register"
                  onClick={() => setMobileOpen(false)}
                  className="rounded-xl bg-brand-600 px-4 py-2.5 text-center text-sm font-medium text-white"
                >
                  Register
                </Link>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Command-palette search overlay */}
      {searchOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Search articles"
          className="fixed inset-0 z-50 flex items-start justify-center bg-neutral-900/40 px-4 pt-20 backdrop-blur-xs"
          onClick={() => setSearchOpen(false)}
        >
          <div
            className="w-full max-w-xl overflow-hidden rounded-2xl border border-neutral-200 bg-white shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <form
              onSubmit={handleSearchSubmit}
              className="flex items-center gap-3 border-b border-neutral-100 p-4"
            >
              <Search className="h-5 w-5 shrink-0 text-brand-600" />
              <input
                ref={searchInputRef}
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search published articles by meaning or keyword..."
                className="w-full bg-transparent text-base text-neutral-900 placeholder:text-neutral-400 focus:outline-none"
              />
              {searching && (
                <Loader2 className="h-4 w-4 shrink-0 animate-spin text-brand-600" />
              )}
              <button
                type="button"
                onClick={() => setSearchOpen(false)}
                aria-label="Close search"
                className="rounded-lg p-1.5 text-neutral-400 hover:bg-neutral-100 hover:text-neutral-600"
              >
                <X className="h-4 w-4" />
              </button>
            </form>

            {suggestions.length > 0 && (
              <ul
                tabIndex={0}
                role="region"
                aria-label="Search results"
                className="max-h-72 divide-y divide-neutral-100 overflow-y-auto overscroll-contain"
              >
                {suggestions.map((item) => (
                  <li key={item.id}>
                    <Link
                      href={`/articles/${item.slug}`}
                      onClick={() => setSearchOpen(false)}
                      className="flex items-center justify-between gap-3 px-4 py-3 text-sm hover:bg-brand-50/50"
                    >
                      <div className="min-w-0">
                        <p className="truncate font-medium text-neutral-900">
                          {item.title}
                        </p>
                        <p className="truncate text-xs text-neutral-500">
                          {item.category_name || "Article"} · {item.read_time_minutes} min read
                        </p>
                      </div>
                      <ArrowUpRight className="h-4 w-4 shrink-0 text-neutral-400" />
                    </Link>
                  </li>
                ))}
              </ul>
            )}

            {searchQuery.trim().length >= 2 && !searching && suggestions.length === 0 && (
              <div className="px-4 py-6 text-center text-xs text-neutral-500">
                No direct title matches. Press Enter to run a full library search.
              </div>
            )}

            <div className="flex items-center justify-between bg-neutral-50/70 px-4 py-3 text-xs text-neutral-500">
              <span>Press Enter to search · Esc to close</span>
              <Link
                href="/articles"
                onClick={() => setSearchOpen(false)}
                className="font-medium text-brand-600 hover:text-brand-700"
              >
                Browse all articles →
              </Link>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
