"use client";

import React, { useState } from "react";
import {
  FileText,
  RefreshCw,
  Trash2,
  CheckCircle2,
  Clock,
  AlertTriangle,
  AlertCircle,
  Loader2,
  Check,
} from "lucide-react";
import { knowledgeApi } from "@/lib/api-client";
import type { KnowledgeDocument } from "@/types";

interface DocumentListProps {
  documents: KnowledgeDocument[];
  selectedIds: string[];
  onToggleSelect: (id: string) => void;
  onRefresh: () => void;
}

function StatusBadge({ status, error }: { status: string; error?: string | null }) {
  if (status === "indexed") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700">
        <CheckCircle2 className="h-3 w-3" />
        Indexed
      </span>
    );
  }
  if (status === "indexing" || status === "indexing_embeddings") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-brand-200 bg-brand-50 px-2.5 py-0.5 text-[11px] font-medium text-brand-700">
        <Loader2 className="h-3 w-3 animate-spin" />
        {status === "indexing_embeddings" ? "Embedding" : "Indexing"}
      </span>
    );
  }
  if (status === "failed") {
    return (
      <span
        title={error || "Indexing failed"}
        className="inline-flex items-center gap-1 rounded-full border border-red-200 bg-red-50 px-2.5 py-0.5 text-[11px] font-medium text-red-700"
      >
        <AlertTriangle className="h-3 w-3" />
        Failed
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-neutral-200 bg-neutral-50 px-2.5 py-0.5 text-[11px] font-medium text-neutral-600">
      <Clock className="h-3 w-3" />
      Pending
    </span>
  );
}

export function DocumentList({
  documents,
  selectedIds,
  onToggleSelect,
  onRefresh,
}: DocumentListProps) {
  const [busyAction, setBusyAction] = useState<{
    id: string;
    type: "reindex" | "delete";
  } | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  async function handleReindex(id: string) {
    setActionError(null);
    setBusyAction({ id, type: "reindex" });
    try {
      await knowledgeApi.reindexDocument(id);
      onRefresh();
    } catch {
      setActionError("Could not start re-indexing. Please try again.");
    } finally {
      setBusyAction(null);
    }
  }

  async function handleDelete(id: string) {
    setActionError(null);
    setBusyAction({ id, type: "delete" });
    try {
      await knowledgeApi.deleteDocument(id);
      setConfirmDeleteId(null);
      onRefresh();
    } catch {
      setActionError("Could not delete document. Please try again.");
    } finally {
      setBusyAction(null);
    }
  }

  return (
    <div className="rounded-2xl border border-neutral-200 bg-white p-5 space-y-4">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-neutral-900">
            Indexed Library ({documents.length})
          </h2>
          <p className="text-xs text-neutral-500">
            Select documents to scope Q&amp;A, or leave unselected to search all.
          </p>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          className="inline-flex items-center gap-1.5 rounded-xl border border-neutral-200 bg-white px-3 py-2 text-xs font-medium text-neutral-600 hover:border-brand-300 hover:text-brand-600"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {actionError && (
        <div
          role="alert"
          className="flex items-center justify-between gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700"
        >
          <span className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            {actionError}
          </span>
          <button
            type="button"
            onClick={() => setActionError(null)}
            className="font-medium underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {documents.length === 0 ? (
        <div className="rounded-xl border border-dashed border-neutral-200 bg-neutral-50/50 p-6 text-center text-xs text-neutral-500">
          No documents uploaded yet. Upload a PDF, TXT, or Markdown file above.
        </div>
      ) : (
        <div className="relative">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-x-0 top-0 z-10 h-4 bg-gradient-to-b from-white to-transparent"
          />
          <div
            tabIndex={0}
            role="region"
            aria-label="Indexed documents"
            className="scroll-hidden overscroll-contain max-h-[420px] space-y-2.5 overflow-y-auto py-1 pr-1"
          >
          {documents.map((doc) => {
            const selected = selectedIds.includes(doc.id);
            const isReindexing =
              busyAction?.id === doc.id && busyAction.type === "reindex";
            const isDeleting =
              busyAction?.id === doc.id && busyAction.type === "delete";
            const isBusy = busyAction?.id === doc.id;
            const confirming = confirmDeleteId === doc.id;

            return (
              <div
                key={doc.id}
                className={`rounded-xl border p-3.5 transition ${
                  selected
                    ? "border-brand-300 bg-brand-50/30"
                    : "border-neutral-200 bg-white hover:border-neutral-300"
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <button
                    type="button"
                    role="checkbox"
                    aria-checked={selected}
                    onClick={() => onToggleSelect(doc.id)}
                    className="flex min-w-0 flex-1 items-start gap-2.5 text-left"
                  >
                    <span
                      className={`mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded border ${
                        selected
                          ? "border-brand-600 bg-brand-600 text-white"
                          : "border-neutral-300 bg-white"
                      }`}
                    >
                      {selected && <Check className="h-3 w-3" />}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-1.5">
                        <FileText className="h-3.5 w-3.5 shrink-0 text-brand-600" />
                        <p className="truncate text-sm font-medium text-neutral-900">
                          {doc.title}
                        </p>
                      </div>
                      <p className="mt-1 text-[11px] text-neutral-500">
                        {doc.page_count}p · {doc.chunk_count} sections ·{" "}
                        <span className="capitalize">{doc.visibility}</span>
                      </p>
                      {(doc.index_status === "indexing" ||
                        doc.index_status === "indexing_embeddings") && (
                        <div className="mt-2 space-y-1">
                          <div className="flex items-center justify-between text-[11px] text-neutral-500">
                            <span className="capitalize">
                              {doc.index_stage === "embedding" &&
                              (doc.chunks_total ?? 0) > 0
                                ? `Embedding ${doc.chunks_done ?? 0}/${doc.chunks_total} chunks...`
                                : doc.index_stage
                                ? `${doc.index_stage}...`
                                : "Indexing..."}
                            </span>
                            <span>{doc.index_progress ?? 0}%</span>
                          </div>
                          <div className="h-1.5 w-full overflow-hidden rounded-full bg-neutral-100">
                            <div
                              className="h-full rounded-full bg-brand-600 transition-all duration-300"
                              style={{
                                width: `${Math.max(4, Math.min(100, doc.index_progress ?? 5))}%`,
                              }}
                            />
                          </div>
                        </div>
                      )}
                      {doc.index_error && (
                        <p className="mt-1 text-[11px] text-red-600 line-clamp-2">
                          {doc.index_error}
                        </p>
                      )}
                    </div>
                  </button>

                  <StatusBadge status={doc.index_status} error={doc.index_error} />
                </div>

                <div className="mt-3 flex items-center justify-end gap-2 border-t border-neutral-100 pt-2.5">
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => handleReindex(doc.id)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-neutral-200 bg-white px-3 py-1.5 text-xs font-medium text-neutral-600 hover:border-brand-300 hover:text-brand-600 disabled:opacity-50"
                  >
                    <RefreshCw
                      className={`h-3.5 w-3.5 ${isReindexing ? "animate-spin" : ""}`}
                    />
                    {isReindexing ? "Queuing..." : "Reindex"}
                  </button>

                  {confirming ? (
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => handleDelete(doc.id)}
                        className="inline-flex items-center gap-1 rounded-lg bg-red-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-red-700 disabled:opacity-50"
                      >
                        {isDeleting && <Loader2 className="h-3 w-3 animate-spin" />}
                        Confirm Delete
                      </button>
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => setConfirmDeleteId(null)}
                        className="rounded-lg border border-neutral-200 bg-white px-2.5 py-1.5 text-xs font-medium text-neutral-600 hover:bg-neutral-50"
                      >
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => setConfirmDeleteId(doc.id)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-neutral-200 bg-white px-3 py-1.5 text-xs font-medium text-neutral-600 hover:border-red-300 hover:text-red-600 disabled:opacity-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Delete
                    </button>
                  )}
                </div>
              </div>
            );
          })}
          </div>
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-x-0 bottom-0 z-10 h-4 bg-gradient-to-t from-white to-transparent"
          />
        </div>
      )}
    </div>
  );
}
