"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  BookOpen,
  Bot,
  CheckSquare,
  FilePlus2,
  FileText,
  Globe,
  Image as ImageIcon,
  LayoutDashboard,
  LogOut,
  Menu,
  Shield,
  X,
} from "lucide-react";
import { useAuth } from "@/lib/auth";
import { approvalApi } from "@/lib/api-client";
import { BrandLogo } from "@/components/ui/BrandLogo";
import { NotificationBell } from "@/components/notifications/NotificationBell";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const {
    user,
    role,
    loading,
    isAdmin,
    isEditor,
    isUser,
    isReviewer,
    isLoggingOut,
    logout,
  } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  useEffect(() => {
    if (!loading && !user && !isLoggingOut.current) {
      router.replace("/login");
    }
  }, [loading, user, isLoggingOut, router]);

  useEffect(() => {
    setMobileNavOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!mobileNavOpen) return;
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") setMobileNavOpen(false);
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [mobileNavOpen]);

  const { data: pendingApprovals = [] } = useQuery({
    queryKey: ["pending-approvals"],
    queryFn: () => approvalApi.list("pending"),
    enabled: !!user && isReviewer,
    refetchInterval: 5000,
  });

  if (loading || !user) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-white text-sm text-neutral-500">
        <span className="inline-flex items-center gap-2">
          <span className="h-2 w-2 rounded-full bg-brand-600 animate-pulse" />
          Loading workspace...
        </span>
      </div>
    );
  }

  const navItems: {
    name: string;
    href: string;
    icon: React.ComponentType<{ className?: string }>;
    badge?: number;
  }[] = isAdmin
    ? [{ name: "Dashboard", href: "/dashboard", icon: LayoutDashboard }]
    : [
        { name: "All Articles", href: "/all-articles", icon: Globe },
        { name: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
      ];

  if (isUser) {
    navItems.push({ name: "My Articles", href: "/content", icon: FileText });
    navItems.push({ name: "New Article", href: "/content/new", icon: FilePlus2 });
  } else if (isEditor) {
    navItems.push({
      name: "Review Queue",
      href: "/approvals",
      icon: CheckSquare,
      badge: pendingApprovals.length > 0 ? pendingApprovals.length : undefined,
    });
    navItems.push({ name: "Articles", href: "/content", icon: FileText });
  } else if (isAdmin) {
    navItems.push({ name: "Manage Content", href: "/content", icon: FileText });
    navItems.push({
      name: "Review Queue",
      href: "/approvals",
      icon: CheckSquare,
      badge: pendingApprovals.length > 0 ? pendingApprovals.length : undefined,
    });
    navItems.push({ name: "Users & Roles", href: "/admin/users", icon: Shield });
  }

  if (!isAdmin) {
    navItems.push({
      name: "Knowledge Assistant",
      href: "/knowledge",
      icon: BookOpen,
    });
  }
  navItems.push({ name: "Media", href: "/media", icon: ImageIcon });
  navItems.push({ name: "AI Agents", href: "/agents", icon: Bot });
  if (isReviewer) {
    navItems.push({ name: "Activity Log", href: "/activity", icon: Activity });
  }

  const isNavActive = (href: string) =>
    href === "/dashboard"
      ? pathname === "/dashboard"
      : pathname === href ||
      (href !== "/content/new" && pathname.startsWith(href));

  return (
    <div className="flex min-h-screen flex-col bg-transparent text-neutral-900">
      {/* Top Navbar */}
      <header className="sticky top-0 z-40 border-b border-neutral-200 bg-white/95 backdrop-blur">
        <div className="flex h-16 w-full items-center justify-between gap-4 px-4 sm:px-6">
          <div className="flex items-center gap-4 min-w-0 flex-1">
            <Link href="/" className="flex items-center gap-2.5 shrink-0">
              <BrandLogo className="h-8 w-8" />
              <span className="text-sm font-semibold tracking-tight text-neutral-900 whitespace-nowrap">
                AI-Native Journal
              </span>
            </Link>

            <nav
              aria-label="Workspace navigation"
              className="hidden lg:flex items-center gap-1 overflow-x-auto"
            >
              {navItems.map((item) => {
                const Icon = item.icon;
                const active = isNavActive(item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`inline-flex items-center gap-1.5 rounded-xl px-2.5 py-2 text-xs font-medium whitespace-nowrap transition ${active
                      ? "bg-brand-50 text-brand-600"
                      : "text-neutral-600 hover:bg-neutral-100/70 hover:text-neutral-900"
                      }`}
                  >
                    <Icon
                      className={`h-3.5 w-3.5 ${active ? "text-brand-600" : "text-neutral-400"
                        }`}
                    />
                    <span>{item.name}</span>
                    {item.badge !== undefined && (
                      <span className="ml-0.5 rounded-full bg-brand-600 px-1.5 py-0.5 text-[10px] font-semibold leading-none text-white">
                        {item.badge}
                      </span>
                    )}
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <NotificationBell />
            <div className="hidden sm:flex items-center gap-2 rounded-xl border border-neutral-200 bg-neutral-50/70 px-3 py-1.5">
              <span className="max-w-[140px] truncate text-xs font-medium text-neutral-800">
                {user.full_name}
              </span>
              <span className="rounded-md border border-brand-200 bg-brand-50 px-1.5 py-0.5 text-[10px] font-medium capitalize text-brand-700">
                {role}
              </span>
            </div>

            <button
              type="button"
              onClick={() => logout()}
              title="Sign out"
              aria-label="Sign out"
              className="hidden sm:inline-flex h-9 items-center gap-1.5 rounded-xl border border-neutral-200 bg-white px-3 text-xs font-medium text-neutral-600 transition hover:border-brand-300 hover:bg-brand-50 hover:text-brand-700"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span>Sign out</span>
            </button>

            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              aria-label="Open navigation"
              aria-expanded={mobileNavOpen}
              className="flex h-10 w-10 items-center justify-center rounded-xl border border-neutral-200 bg-white text-neutral-700 hover:border-brand-300 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
          </div>
        </div>
      </header>

      {/* Mobile / Tablet Slide-over Drawer */}
      {mobileNavOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Workspace navigation"
          className="fixed inset-0 z-50 flex lg:hidden"
          onClick={() => setMobileNavOpen(false)}
        >
          <div className="fixed inset-0 bg-neutral-900/40 backdrop-blur-xs" />
          <div
            className="relative ml-auto flex h-full w-72 max-w-[85vw] flex-col bg-white shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex h-16 items-center justify-between border-b border-neutral-100 px-5">
              <div>
                <div className="text-sm font-semibold text-neutral-900">
                  {user.full_name}
                </div>
                <div className="text-[11px] capitalize font-medium text-brand-600">
                  {role} workspace
                </div>
              </div>
              <button
                type="button"
                onClick={() => setMobileNavOpen(false)}
                aria-label="Close navigation"
                className="flex h-10 w-10 items-center justify-center rounded-lg text-neutral-500 hover:bg-neutral-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <nav
              aria-label="Mobile workspace navigation"
              tabIndex={0}
              role="region"
              className="flex-1 space-y-1 overflow-y-auto overscroll-contain p-3"
            >
              {navItems.map((item) => {
                const Icon = item.icon;
                const active = isNavActive(item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setMobileNavOpen(false)}
                    className={`flex items-center justify-between rounded-xl px-3 py-2.5 text-sm font-medium transition ${active
                      ? "bg-brand-50 text-brand-600"
                      : "text-neutral-600 hover:bg-neutral-50 hover:text-neutral-900"
                      }`}
                  >
                    <span className="flex items-center gap-2.5">
                      <Icon
                        className={`h-4 w-4 ${active ? "text-brand-600" : "text-neutral-400"
                          }`}
                      />
                      {item.name}
                    </span>
                    {item.badge !== undefined && (
                      <span className="rounded-full bg-brand-600 px-2 py-0.5 text-[11px] font-semibold text-white">
                        {item.badge}
                      </span>
                    )}
                  </Link>
                );
              })}
            </nav>

            <div className="border-t border-neutral-100 p-4">
              <button
                type="button"
                onClick={() => {
                  setMobileNavOpen(false);
                  logout();
                }}
                className="flex w-full items-center justify-center gap-2 rounded-xl border border-neutral-200 bg-white px-4 py-2.5 text-sm font-medium text-neutral-700 hover:border-brand-300 hover:bg-brand-50 hover:text-brand-700"
              >
                <LogOut className="h-4 w-4" />
                Sign out
              </button>
            </div>
          </div>
        </div>
      )}

      <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6 md:p-8">
        {children}
      </main>
    </div>
  );
}
