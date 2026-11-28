"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  Edit,
  Eye,
  EyeOff,
  Plus,
  Search,
  Send,
  Trash2,
} from "lucide-react";
import { contentApi } from "@/lib/api-client";
import { useAuth } from "@/lib/auth";
import { CoverImage } from "@/components/ui/CoverImage";

export default function ContentListPage() {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [actionError, setActionError] = useState<{
    message: string;
    articleId?: string;
  } | null>(null);
  const { canEdit, isUser, isAdmin } = useAuth();
  const queryClient = useQueryClient();
  const router = useRouter();

  const extractErr = (err: unknown, fallback: string) => {
    const data = (
      err as { response?: { data?: { message?: string; detail?: string } } }
    )?.response?.data;
    return data?.message || data?.detail || fallback;
  };

  const { data, isLoading } = useQuery({
    queryKey: ["content-list", search, statusFilter],
    queryFn: () =>
      contentApi.list({
        search: search || undefined,
        status: statusFilter || undefined,
      }),
  });

  const submitMut = useMutation({
    mutationFn: (id: string) => contentApi.submit(id),
    onSuccess: () => {
      setActionError(null);
      queryClient.invalidateQueries({ queryKey: ["content-list"] });
      queryClient.invalidateQueries({ queryKey: ["pending-approvals"] });
    },
    onError: (err) =>
      setActionError({ message: extractErr(err, "Failed to submit article.") }),
  });

  const publishMut = useMutation({
    mutationFn: (id: string) => contentApi.publish(id),
    onSuccess: () => {
      setActionError(null);
      queryClient.invalidateQueries({ queryKey: ["content-list"] });
    },
    onError: (err, id) =>
      setActionError({
        message: extractErr(err, "Failed to publish article."),
        articleId: id,
      }),
  });

  const unpublishMut = useMutation({
    mutationFn: (id: string) => contentApi.unpublish(id),
    onSuccess: () => {
      setActionError(null);
      queryClient.invalidateQueries({ queryKey: ["content-list"] });
    },
    onError: (err) =>
      setActionError({
        message: extractErr(err, "Failed to unpublish article."),
      }),
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => contentApi.remove(id),
    onSuccess: () => {
      setActionError(null);
      queryClient.invalidateQueries({ queryKey: ["content-list"] });
    },
    onError: (err) =>
      setActionError({ message: extractErr(err, "Failed to delete article.") }),
  });

  const statusPill = (st: string) => {
    switch (st) {
      case "published":
        return "bg-emerald-50 text-emerald-700 border-emerald-200";
      case "pending_review":
        return "bg-brand-50 text-brand-700 border-brand-200";
      case "approved":
        return "bg-sky-50 text-sky-700 border-sky-200";
      case "rejected":
        return "bg-red-50 text-red-700 border-red-200";
      default:
        return "bg-neutral-100 text-neutral-600 border-neutral-200";
    }
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-neutral-900">
            {isUser ? "My Articles" : "Content Articles"}
          </h1>
          <p className="text-sm text-neutral-500 mt-0.5">
            {isUser
              ? "Draft, submit for editor approval, and publish your approved articles."
              : "View submitted and published articles across the publication."}
          </p>
        </div>
        {canEdit && (
          <Link
            href="/content/new"
            className="px-4 py-2 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-sm font-medium flex items-center gap-2 self-start transition"
          >
            <Plus className="w-4 h-4" />
            New Article
          </Link>
        )}
      </div>

      {actionError && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-xs font-medium text-red-700"
        >
          <span>{actionError.message}</span>
          <div className="flex items-center gap-3">
            {actionError.articleId && (
              <Link
                href={`/content/${actionError.articleId}`}
                className="underline font-semibold hover:text-red-900"
              >
                Open in editor
              </Link>
            )}
            <button
              type="button"
              onClick={() => setActionError(null)}
              className="text-red-500 hover:text-red-800"
            >
              Dismiss
            </button>
          </div>
        </div>
      )}

      <div className="bg-white rounded-2xl border border-neutral-200 p-4 flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-neutral-400 absolute left-3.5 top-3" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by title, summary, or body..."
            className="w-full pl-10 pr-3.5 py-2 rounded-xl border border-neutral-200 bg-neutral-50 text-sm focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-600/20 focus:border-brand-600 transition"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3.5 py-2 rounded-xl border border-neutral-200 bg-neutral-50 text-sm text-neutral-700 focus:outline-none focus:border-brand-600"
        >
          <option value="">All statuses</option>
          <option value="draft">Draft</option>
          <option value="pending_review">Pending review</option>
          <option value="approved">Approved</option>
          <option value="published">Published</option>
          <option value="rejected">Rejected</option>
        </select>
      </div>

      <div
        tabIndex={0}
        role="region"
        aria-label="Articles table"
        className="bg-white rounded-2xl border border-neutral-200 overflow-x-auto overscroll-contain"
      >
        <table className="w-full text-left text-sm">
          <thead className="bg-neutral-50 border-b border-neutral-200 text-xs font-medium text-neutral-500">
            <tr>
              <th className="px-5 py-3.5">Title</th>
              <th className="px-5 py-3.5">Status</th>
              <th className="px-5 py-3.5">Version</th>
              <th className="px-5 py-3.5">Updated</th>
              <th className="px-5 py-3.5 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100">
            {isLoading ? (
              <tr>
                <td colSpan={5} className="py-12 text-center text-xs text-neutral-400">
                  Loading...
                </td>
              </tr>
            ) : data?.items.length === 0 ? (
              <tr>
                <td colSpan={5} className="py-12 text-center text-xs text-neutral-400">
                  No articles found.
                </td>
              </tr>
            ) : (
              data?.items.map((item) => {
                const targetHref =
                  item.status === "published" && item.slug
                    ? `/articles/${item.slug}`
                    : `/content/${item.id}`;
                return (
                <tr
                  key={item.id}
                  onClick={() => router.push(targetHref)}
                  className="cursor-pointer hover:bg-neutral-50/60 transition"
                >
                  <td className="px-5 py-4">
                    <div className="flex items-center gap-3">
                      <div className="h-12 w-12 shrink-0 overflow-hidden rounded-lg border border-neutral-100">
                        <CoverImage
                          src={
                            item.cover_image_srcset?.["400w"] ??
                            item.cover_image_url
                          }
                          alt=""
                          blurDataURL={item.cover_image_blur}
                          aspect="square"
                          compactFallback
                          sizes="48px"
                          className="h-full w-full"
                        />
                      </div>
                      <div className="min-w-0">
                        <div className="font-medium text-neutral-900">
                          {item.title}
                        </div>
                        <div className="text-xs text-neutral-500 line-clamp-1 mt-0.5">
                          {item.summary || "No summary"}
                        </div>
                        {item.status === "rejected" && item.rejection_reason && (
                          <div className="text-xs text-red-600 mt-1">
                            Rejected: &ldquo;{item.rejection_reason}&rdquo;
                          </div>
                        )}
                      </div>
                    </div>
                  </td>
                  <td className="px-5 py-4 whitespace-nowrap">
                    <span
                      className={`inline-flex items-center whitespace-nowrap text-[11px] capitalize px-2.5 py-0.5 rounded-full border font-medium ${statusPill(
                        item.status
                      )}`}
                    >
                      {item.status.replace("_", " ")}
                    </span>
                  </td>
                  <td className="px-5 py-4 text-xs text-neutral-500">
                    v{item.content_version || 1}
                  </td>
                  <td className="px-5 py-4 text-xs text-neutral-500">
                    {new Date(item.updated_at).toLocaleDateString()}
                  </td>
                  <td
                    className="px-5 py-4 text-right"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <div className="inline-flex items-center gap-1.5">
                      {isUser && item.status === "draft" && (
                        <button
                          onClick={() => submitMut.mutate(item.id)}
                          title="Submit for review"
                          className="p-1.5 rounded-lg border border-brand-200 bg-brand-50 text-brand-600 hover:bg-brand-100 transition"
                        >
                          <Send className="w-3.5 h-3.5" />
                        </button>
                      )}
                      {(isUser || isAdmin) && item.status === "approved" && (
                        <button
                          onClick={() => {
                            if (
                              item.cover_image_url &&
                              !item.cover_image_alt?.trim()
                            ) {
                              setActionError({
                                message:
                                  "Please add alt text for the cover image before publishing.",
                                articleId: item.id,
                              });
                              return;
                            }
                            publishMut.mutate(item.id);
                          }}
                          title="Publish article"
                          className="p-1.5 rounded-lg border border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100 transition"
                        >
                          <CheckCircle2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                      {(isUser || isAdmin) && item.status === "published" && (
                        <button
                          onClick={() => unpublishMut.mutate(item.id)}
                          title="Unpublish article"
                          className="p-1.5 rounded-lg border border-neutral-200 bg-white text-neutral-600 hover:bg-neutral-100 transition"
                        >
                          <EyeOff className="w-3.5 h-3.5" />
                        </button>
                      )}
                      <Link
                        href={`/content/${item.id}`}
                        className="p-1.5 rounded-lg border border-neutral-200 bg-white text-neutral-600 hover:bg-neutral-100 transition"
                        title={canEdit ? "Edit" : "View"}
                      >
                        {canEdit ? (
                          <Edit className="w-3.5 h-3.5" />
                        ) : (
                          <Eye className="w-3.5 h-3.5" />
                        )}
                      </Link>
                      {(isAdmin || (isUser && item.status !== "published")) && (
                        <button
                          onClick={() => deleteMut.mutate(item.id)}
                          title="Delete"
                          className="p-1.5 rounded-lg border border-neutral-200 bg-white text-neutral-400 hover:text-red-600 hover:border-red-200 hover:bg-red-50 transition"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
