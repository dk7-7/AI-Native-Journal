"use client";

import React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  Bot,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  FileEdit,
  FileText,
} from "lucide-react";
import { agentsApi, dashboardApi } from "@/lib/api-client";
import { useAuth } from "@/lib/auth";
import { CoverImage } from "@/components/ui/CoverImage";

export default function DashboardPage() {
  const { user, canEdit, isAdmin, isEditor, isReviewer } = useAuth();

  const { data: dashboard, isLoading } = useQuery({
    queryKey: ["dashboard-stats", user?.id ?? "anon"],
    queryFn: dashboardApi.stats,
    enabled: !!user,
    refetchInterval: 5000,
  });

  const { data: aiActivity } = useQuery({
    queryKey: ["ai-activity-status", user?.id ?? "anon"],
    queryFn: agentsApi.activityStatus,
    enabled: !!user,
    refetchInterval: 5000,
  });

  const scope = dashboard?.scope ?? (isAdmin ? "all" : "own");
  const counts = dashboard?.stats ?? {
    drafts: 0,
    pending_review: 0,
    approved: 0,
    published: 0,
  };
  const recentArticles = dashboard?.recent ?? [];
  const needsReview = dashboard?.needs_review ?? [];
  const reviewQueueCount =
    dashboard?.review_queue_count ?? dashboard?.pending_approvals ?? 0;

  const subtitle = isAdmin
    ? "System overview across all authors."
    : "Your drafts and publishing progress.";

  return (
    <div className="max-w-5xl mx-auto space-y-8">
      <div className="bg-white rounded-2xl border border-neutral-200 p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-neutral-900">
            Welcome, {user?.full_name}
          </h1>
          <p className="text-sm text-neutral-500 mt-1">{subtitle}</p>
        </div>
        <div className="flex items-center gap-3">
          {canEdit && (
            <Link
              href="/content/new"
              className="px-4 py-2 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-sm font-medium flex items-center gap-2 transition"
            >
              <FileEdit className="w-4 h-4" />
              New Article
            </Link>
          )}
          {isReviewer && (
            <Link
              href="/approvals"
              className="px-4 py-2 rounded-xl bg-white hover:bg-brand-50 text-neutral-700 border border-neutral-200 text-sm font-medium transition"
            >
              Review Queue ({isLoading ? "…" : reviewQueueCount})
            </Link>
          )}
        </div>
      </div>

      <div className="space-y-3">
        {isAdmin && (
          <div className="flex items-center justify-end">
            <span className="inline-flex items-center rounded-full border border-brand-200 bg-brand-50 px-2.5 py-0.5 text-[11px] font-medium text-brand-700">
              All authors
            </span>
          </div>
        )}

        {isLoading ? (
          <div
            className={`grid grid-cols-1 sm:grid-cols-2 ${
              isEditor ? "lg:grid-cols-5" : "lg:grid-cols-4"
            } gap-4`}
          >
            {Array.from({ length: isEditor ? 5 : 4 }).map((_, i) => (
              <div
                key={i}
                className="bg-white rounded-2xl border border-neutral-200 p-5 animate-pulse"
              >
                <div className="flex items-center justify-between">
                  <div className="h-3 w-20 rounded bg-neutral-100" />
                  <div className="h-4 w-4 rounded bg-neutral-100" />
                </div>
                <div className="h-8 w-12 rounded bg-neutral-100 mt-3" />
              </div>
            ))}
          </div>
        ) : (
          <div
            className={`grid grid-cols-1 sm:grid-cols-2 ${
              isEditor ? "lg:grid-cols-5" : "lg:grid-cols-4"
            } gap-4`}
          >
            <div className="bg-white rounded-2xl border border-neutral-200 p-5">
              <div className="flex items-center justify-between text-xs font-medium text-neutral-500">
                <span>Drafts</span>
                <FileText className="w-4 h-4 text-neutral-400" />
              </div>
              <div className="text-3xl font-semibold text-neutral-900 mt-2">
                {counts.drafts}
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-neutral-200 p-5">
              <div className="flex items-center justify-between text-xs font-medium text-brand-600">
                <span>Pending Review</span>
                <Clock className="w-4 h-4 text-brand-600" />
              </div>
              <div className="text-3xl font-semibold text-brand-600 mt-2">
                {counts.pending_review}
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-neutral-200 p-5">
              <div className="flex items-center justify-between text-xs font-medium text-neutral-500">
                <span>Approved</span>
                <CheckCircle2 className="w-4 h-4 text-neutral-400" />
              </div>
              <div className="text-3xl font-semibold text-neutral-900 mt-2">
                {counts.approved}
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-neutral-200 p-5">
              <div className="flex items-center justify-between text-xs font-medium text-emerald-600">
                <span>Published</span>
                <CheckCircle2 className="w-4 h-4 text-emerald-500" />
              </div>
              <div className="text-3xl font-semibold text-emerald-600 mt-2">
                {counts.published}
              </div>
            </div>

            {isEditor && (
              <Link
                href="/approvals"
                className="bg-white rounded-2xl border border-brand-200 p-5 hover:border-brand-300 hover:bg-brand-50/40 transition block"
              >
                <div className="flex items-center justify-between text-xs font-medium text-brand-700">
                  <span>Awaiting your review</span>
                  <ClipboardCheck className="w-4 h-4 text-brand-600" />
                </div>
                <div className="text-3xl font-semibold text-brand-700 mt-2">
                  {reviewQueueCount}
                </div>
              </Link>
            )}
          </div>
        )}
      </div>

      {isEditor && (
        <div className="bg-white rounded-2xl border border-neutral-200 p-6">
          <div className="flex items-center justify-between pb-4 border-b border-neutral-100">
            <h2 className="font-semibold text-neutral-900 flex items-center gap-2">
              <ClipboardCheck className="w-4 h-4 text-brand-600" />
              Needs review
            </h2>
            <Link
              href="/approvals"
              className="text-xs font-medium text-brand-600 hover:text-brand-700"
            >
              Open queue
            </Link>
          </div>
          <div className="divide-y divide-neutral-100 mt-2">
            {isLoading ? (
              <div className="py-6 space-y-3 animate-pulse">
                <div className="h-4 w-2/3 rounded bg-neutral-100" />
                <div className="h-4 w-1/2 rounded bg-neutral-100" />
              </div>
            ) : needsReview.length === 0 ? (
              <p className="py-6 text-center text-xs text-neutral-400">
                No articles from other authors are awaiting review.
              </p>
            ) : (
              needsReview.map((item) => (
                <Link
                  key={item.id}
                  href="/approvals"
                  className="py-3 flex items-center justify-between gap-4 text-xs hover:bg-neutral-50/70 rounded-lg px-2 -mx-2 transition"
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <span className="px-2 py-0.5 rounded-full bg-brand-50 text-brand-700 text-[11px] font-medium shrink-0">
                      Pending review
                    </span>
                    <span className="font-medium text-neutral-800 truncate">
                      {item.title}
                    </span>
                    {item.author_name && (
                      <span className="text-neutral-500 shrink-0">
                        by {item.author_name}
                      </span>
                    )}
                  </div>
                  <span className="text-neutral-400 shrink-0">
                    {new Date(item.updated_at).toLocaleDateString()}
                  </span>
                </Link>
              ))
            )}
          </div>
        </div>
      )}

      <div className="bg-white rounded-2xl border border-neutral-200 p-6">
        <div className="flex items-center justify-between pb-4 border-b border-neutral-100">
          <h2 className="font-semibold text-neutral-900 flex items-center gap-2">
            <FileText className="w-4 h-4 text-brand-600" />
            Recent Articles
          </h2>
          <Link
            href="/content"
            className="text-xs font-medium text-brand-600 hover:text-brand-700"
          >
            View all
          </Link>
        </div>
        <div className="divide-y divide-neutral-100 mt-2">
          {isLoading ? (
            <div className="py-6 space-y-3 animate-pulse">
              {Array.from({ length: 3 }).map((_, i) => (
                <div key={i} className="h-8 w-full rounded bg-neutral-100" />
              ))}
            </div>
          ) : recentArticles.length === 0 ? (
            <div className="py-8 text-center space-y-3">
              <p className="text-xs text-neutral-500">
                {canEdit
                  ? "You haven't written anything yet. Start your first draft."
                  : "No articles found."}
              </p>
              {canEdit && (
                <Link
                  href="/content/new"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-brand-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-brand-700 transition"
                >
                  <FileEdit className="w-3.5 h-3.5" />
                  New Article
                </Link>
              )}
            </div>
          ) : (
            recentArticles.map((item) => (
              <Link
                key={item.id}
                href={`/content/${item.id}`}
                className="py-3 flex items-center justify-between gap-4 text-xs hover:bg-neutral-50/70 rounded-lg px-2 -mx-2 transition"
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <div className="h-9 w-9 shrink-0 overflow-hidden rounded-md border border-neutral-100">
                    <CoverImage
                      src={
                        item.cover_image_srcset?.["400w"] ??
                        item.cover_image_url
                      }
                      alt=""
                      blurDataURL={item.cover_image_blur}
                      aspect="square"
                      compactFallback
                      sizes="36px"
                      className="h-full w-full"
                    />
                  </div>
                  <span className="px-2 py-0.5 rounded-full bg-brand-50 text-brand-700 text-[11px] font-medium capitalize shrink-0">
                    {item.status.replace("_", " ")}
                  </span>
                  <span className="font-medium text-neutral-800 truncate">
                    {item.title}
                  </span>
                  {scope === "all" && item.author_name && (
                    <span className="text-neutral-500 shrink-0">
                      by {item.author_name}
                    </span>
                  )}
                  <span className="text-neutral-400 shrink-0">
                    v{item.content_version}
                  </span>
                </div>
                <span className="text-neutral-400 shrink-0">
                  {new Date(item.updated_at).toLocaleDateString()}
                </span>
              </Link>
            ))
          )}
        </div>
      </div>

      {/* AI Activity Status Card */}
      <div className="bg-white rounded-2xl border border-neutral-200 p-6">
        <div className="flex items-center justify-between pb-4 border-b border-neutral-100">
          <h2 className="font-semibold text-neutral-900 flex items-center gap-2">
            <Bot className="w-4 h-4 text-brand-600" />
            AI Activity Status
          </h2>
          <Link
            href="/agents"
            className="text-xs font-medium text-brand-600 hover:text-brand-700"
          >
            Open AI Agents
          </Link>
        </div>
        <div className="mt-4 grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          <div className="rounded-xl border border-neutral-200 bg-neutral-50 p-3">
            <p className="text-neutral-500">Agent Runs</p>
            <p className="mt-1 text-lg font-semibold text-neutral-900">
              {aiActivity?.total_runs ?? 0}
            </p>
          </div>
          <div className="rounded-xl border border-neutral-200 bg-neutral-50 p-3">
            <p className="text-neutral-500">Success Rate</p>
            <p className="mt-1 text-lg font-semibold text-neutral-900">
              {aiActivity?.success_rate ?? 0}%
            </p>
          </div>
          <div className="rounded-xl border border-neutral-200 bg-neutral-50 p-3">
            <p className="text-neutral-500">Docs Indexing</p>
            <p className="mt-1 text-lg font-semibold text-neutral-900">
              {aiActivity?.active_indexing_jobs ?? 0}
            </p>
          </div>
          <div className="rounded-xl border border-neutral-200 bg-neutral-50 p-3">
            <p className="text-neutral-500">Media Analyzing</p>
            <p className="mt-1 text-lg font-semibold text-neutral-900">
              {aiActivity?.active_media_jobs ?? 0}
            </p>
          </div>
        </div>
        {aiActivity && aiActivity.recent_runs.length > 0 && (
          <div className="mt-4 divide-y divide-neutral-100">
            {aiActivity.recent_runs.slice(0, 4).map((run) => (
              <div
                key={run.id}
                className="py-2 flex items-center justify-between gap-3 text-xs"
              >
                <span className="truncate font-medium text-neutral-800">
                  {run.task}
                </span>
                <span className="shrink-0 rounded-full border border-neutral-200 bg-neutral-50 px-2 py-0.5 text-[11px] capitalize text-neutral-600">
                  {run.status}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
