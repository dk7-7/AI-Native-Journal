"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  FileText,
  Image as ImageIcon,
  Loader2,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { contentApi, mediaApi } from "@/lib/api-client";
import type { MediaAsset } from "@/types";

function AuthMediaThumb({
  url,
  alt,
  kind,
  className = "",
}: {
  url?: string | null;
  alt: string;
  kind: string;
  className?: string;
}) {
  const [blobUrl, setBlobUrl] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    let created: string | null = null;
    if (!url || kind !== "image") {
      setBlobUrl(null);
      return;
    }
    mediaApi
      .fetchBlobUrl(url)
      .then((u) => {
        created = u;
        if (active) setBlobUrl(u);
      })
      .catch(() => {
        if (active) setBlobUrl(null);
      });
    return () => {
      active = false;
      if (created) URL.revokeObjectURL(created);
    };
  }, [url, kind]);

  if (kind !== "image" || !blobUrl) {
    return (
      <div
        className={`flex items-center justify-center bg-brand-50 text-brand-600 ${className}`}
      >
        {kind === "image" ? (
          <ImageIcon className="h-7 w-7 opacity-60" />
        ) : (
          <FileText className="h-7 w-7 opacity-70" />
        )}
      </div>
    );
  }

  return <img src={blobUrl} alt={alt} className={`object-cover ${className}`} />;
}

function StatusBadge({ status }: { status: MediaAsset["analysis_status"] }) {
  if (status === "done") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
        <Check className="h-3 w-3" />
        Analyzed
      </span>
    );
  }
  if (status === "analyzing" || status === "pending") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-brand-200 bg-brand-50 px-2 py-0.5 text-[11px] font-medium text-brand-700">
        <Loader2 className="h-3 w-3 animate-spin" />
        {status === "analyzing" ? "Analyzing" : "Queued"}
      </span>
    );
  }
  return (
    <span className="inline-flex items-center rounded-full border border-red-200 bg-red-50 px-2 py-0.5 text-[11px] font-medium text-red-700">
      Failed
    </span>
  );
}

export default function MediaLibraryPage() {
  const queryClient = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [searchQuery, setSearchQuery] = useState("");
  const [submittedQuery, setSubmittedQuery] = useState("");
  const [kindFilter, setKindFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [tagFilter, setTagFilter] = useState("");
  const [dragActive, setDragActive] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<Record<string, number>>({});
  const [uploadError, setUploadError] = useState<string | null>(null);

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [coverContentId, setCoverContentId] = useState("");
  const [coverMessage, setCoverMessage] = useState<string | null>(null);

  // Editable review state
  const [editDesc, setEditDesc] = useState("");
  const [editCategory, setEditCategory] = useState("");
  const [editTags, setEditTags] = useState("");
  const [editAlt, setEditAlt] = useState("");
  const [editOcr, setEditOcr] = useState("");

  const { data: listData, isLoading } = useQuery({
    queryKey: ["media-list", submittedQuery, kindFilter, categoryFilter, tagFilter],
    queryFn: () =>
      submittedQuery.trim()
        ? mediaApi.search({
            q: submittedQuery.trim(),
            kind: kindFilter || undefined,
            category: categoryFilter || undefined,
            tag: tagFilter || undefined,
          })
        : mediaApi.list({
            kind: kindFilter || undefined,
            category: categoryFilter || undefined,
            tag: tagFilter || undefined,
          }),
    refetchInterval: (query) => {
      const items = query.state.data?.items ?? [];
      return items.some(
        (m) => m.analysis_status === "pending" || m.analysis_status === "analyzing"
      )
        ? 3000
        : false;
    },
  });

  const assets = useMemo(() => listData?.items ?? [], [listData]);
  const flaggedCount = useMemo(
    () =>
      assets.filter((a) => {
        if (a.kind !== "document") return false;
        const exif = (a.exif ?? {}) as Record<string, unknown>;
        if (exif.user_reviewed) return false;
        const d = (a.ai_description ?? "").trim();
        const o = (a.ocr_text ?? "").trim();
        const isPref = Boolean(d && o && d.slice(0, 60).toLowerCase() === o.slice(0, 60).toLowerCase());
        const isTrunc = d.endsWith("...") || d.endsWith("…");
        return a.analysis_status === "failed" || isPref || isTrunc || Boolean(exif.needs_review);
      }).length,
    [assets]
  );
  const [showFullSummary, setShowFullSummary] = useState(false);
  const selected = useMemo(
    () => assets.find((a) => a.id === selectedId) ?? null,
    [assets, selectedId]
  );

  useEffect(() => {
    if (!selected) return;
    setEditDesc(selected.ai_description ?? "");
    setEditCategory(selected.ai_category ?? "");
    setEditTags((selected.ai_tags ?? []).join(", "));
    setEditAlt(selected.alt_text ?? "");
    setEditOcr(selected.ocr_text ?? "");
    setShowFullSummary(false);
    setConfirmDelete(false);
    setCoverMessage(null);
  }, [selected]);

  const { data: similarData } = useQuery({
    queryKey: ["media-similar", selected?.id],
    queryFn: () => mediaApi.similar(selected!.id),
    enabled: !!selected && selected.kind === "image",
  });

  const { data: myArticles } = useQuery({
    queryKey: ["media-cover-articles"],
    queryFn: () => contentApi.list({ size: 50 }),
    enabled: !!selected && selected.kind === "image",
  });

  const handleFiles = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    setUploadError(null);
    for (const f of Array.from(files)) {
      const key = `${f.name}-${f.size}`;
      setUploadProgress((p) => ({ ...p, [key]: 5 }));
      try {
        await mediaApi.upload(f, (pct) =>
          setUploadProgress((p) => ({ ...p, [key]: pct }))
        );
        queryClient.invalidateQueries({ queryKey: ["media-list"] });
      } catch (err: unknown) {
        const data = (err as { response?: { data?: { message?: unknown; detail?: unknown } } })
          ?.response?.data;
        const raw = data?.message ?? data?.detail;
        let msg = `Failed to upload ${f.name}`;
        if (typeof raw === "string") {
          msg = raw;
        } else if (Array.isArray(raw)) {
          msg = raw
            .map((e) => (typeof e === "object" && e && "msg" in e ? String((e as { msg: unknown }).msg) : String(e)))
            .join(", ");
        } else if (typeof raw === "object" && raw && "msg" in raw) {
          msg = String((raw as { msg: unknown }).msg);
        }
        setUploadError(msg);
      } finally {
        setTimeout(() => {
          setUploadProgress((p) => {
            const copy = { ...p };
            delete copy[key];
            return copy;
          });
        }, 800);
      }
    }
  };

  const saveMut = useMutation({
    mutationFn: () =>
      mediaApi.update(selected!.id, {
        ai_description: editDesc,
        ai_category: editCategory,
        ai_tags: editTags
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
        alt_text: editAlt,
        ocr_text: editOcr,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["media-list"] });
    },
  });

  const reanalyzeMut = useMutation({
    mutationFn: (id: string) => mediaApi.reanalyze(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["media-list"] });
    },
  });

  const reanalyzeFlaggedMut = useMutation({
    mutationFn: () => mediaApi.reanalyzeFlagged(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["media-list"] });
    },
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => mediaApi.remove(id),
    onSuccess: () => {
      setSelectedId(null);
      setConfirmDelete(false);
      queryClient.invalidateQueries({ queryKey: ["media-list"] });
    },
  });

  const coverMut = useMutation({
    mutationFn: () =>
      mediaApi.useAsCover(selected!.id, coverContentId, editAlt || undefined),
    onSuccess: () => {
      setCoverMessage("Applied as article cover.");
      queryClient.invalidateQueries({ queryKey: ["content-list"] });
    },
  });

  return (
    <div className="mx-auto flex h-[calc(100vh-5.5rem)] max-w-6xl flex-col gap-5 overflow-hidden">
      {/* Fixed Heading */}
      <div className="flex shrink-0 flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-neutral-900">
            Media Intelligence Library
          </h1>
          <p className="mt-0.5 text-sm text-neutral-500">
            Upload images and documents for multimodal tagging, OCR, hybrid search, and cover reuse.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {flaggedCount > 0 && (
            <button
              type="button"
              onClick={() => reanalyzeFlaggedMut.mutate()}
              disabled={reanalyzeFlaggedMut.isPending}
              className="inline-flex items-center gap-1.5 rounded-xl border border-neutral-200 bg-white px-3.5 py-2 text-xs font-medium text-neutral-700 transition hover:bg-neutral-50 disabled:opacity-50"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Re-analyze flagged items ({flaggedCount})
            </button>
          )}
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="inline-flex items-center gap-2 rounded-xl bg-brand-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-brand-700"
          >
            <Upload className="h-4 w-4" />
            Upload Media
          </button>
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".jpg,.jpeg,.png,.webp,.pdf,.txt"
            onChange={(e) => handleFiles(e.target.files)}
            className="hidden"
          />
        </div>
      </div>

      {/* Scrolling Content */}
      <div className="min-h-0 flex-1 space-y-5 overflow-y-auto pr-1 pb-6">
        {/* Dropzone */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragActive(false);
            handleFiles(e.dataTransfer.files);
          }}
          onClick={() => fileInputRef.current?.click()}
          className={`cursor-pointer rounded-2xl border-2 border-dashed p-5 text-center transition ${
            dragActive
              ? "border-brand-600 bg-brand-50/70"
              : "border-neutral-200 bg-white hover:border-brand-300"
          }`}
        >
          <p className="text-sm font-medium text-neutral-800">
            Drop JPG, PNG, WebP, PDF, or TXT files here (max 10 MB)
          </p>
          <p className="mt-1 text-xs text-neutral-500">
            EXIF GPS is stripped automatically, 400w WebP thumbnails are generated, and Gemini indexes visual tags & OCR text.
          </p>
        </div>

        {Object.keys(uploadProgress).length > 0 && (
          <div className="space-y-2 rounded-2xl border border-neutral-200 bg-white p-4">
            {Object.entries(uploadProgress).map(([key, pct]) => (
              <div key={key} className="space-y-1">
                <div className="flex justify-between text-xs text-neutral-600">
                  <span className="truncate">{key.split("-")[0]}</span>
                  <span>{pct}%</span>
                </div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-neutral-100">
                  <div
                    className="h-full rounded-full bg-brand-600 transition-all"
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        )}

        {uploadError && (
          <div className="rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-xs font-medium text-red-700">
            {uploadError}
          </div>
        )}

        {/* Search & Filters */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            setSubmittedQuery(searchQuery);
          }}
          className="flex flex-col gap-3 rounded-2xl border border-neutral-200 bg-white p-4 sm:flex-row"
        >
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-2.5 h-4 w-4 text-neutral-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder='Search naturally (e.g. "red car near a building" or OCR text)...'
              className="w-full rounded-xl border border-neutral-200 bg-neutral-50 py-2 pl-10 pr-3.5 text-sm focus:border-brand-600 focus:bg-white focus:outline-none"
            />
          </div>
          <select
            value={kindFilter}
            onChange={(e) => setKindFilter(e.target.value)}
            className="rounded-xl border border-neutral-200 bg-neutral-50 px-3 py-2 text-sm text-neutral-700"
          >
            <option value="">All types</option>
            <option value="image">Images</option>
            <option value="document">Documents</option>
          </select>
          <input
            type="text"
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            list="media-category-options"
            placeholder="Category..."
            className="w-full rounded-xl border border-neutral-200 bg-neutral-50 px-3 py-2 text-sm sm:w-36"
          />
          <datalist id="media-category-options">
            <option value="Others" />
          </datalist>
          <input
            type="text"
            value={tagFilter}
            onChange={(e) => setTagFilter(e.target.value)}
            placeholder="Tag..."
            className="w-full rounded-xl border border-neutral-200 bg-neutral-50 px-3 py-2 text-sm sm:w-32"
          />
          <button
            type="submit"
            className="rounded-xl bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
          >
            Search
          </button>
        </form>

        {/* Grid */}
        {isLoading ? (
          <div className="rounded-2xl border border-neutral-200 bg-white py-16 text-center text-sm text-neutral-500">
            Loading media library...
          </div>
        ) : assets.length === 0 ? (
          <div className="rounded-2xl border border-neutral-200 bg-white py-16 text-center text-sm text-neutral-500">
            No media assets found. Upload an image or document to get started.
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {assets.map((asset) => (
              <button
                key={asset.id}
                type="button"
                onClick={() => setSelectedId(asset.id)}
                className={`group flex flex-col overflow-hidden rounded-2xl border text-left transition ${
                  selectedId === asset.id
                    ? "border-brand-600 bg-brand-50/30 ring-2 ring-brand-600/20"
                    : "border-neutral-200 bg-white hover:border-brand-300"
                }`}
              >
                <div className="relative aspect-[4/3] w-full overflow-hidden bg-neutral-100">
                  <AuthMediaThumb
                    url={asset.thumbnail_url || asset.file_url}
                    alt={asset.alt_text || asset.filename}
                    kind={asset.kind}
                    className="h-full w-full transition duration-300 group-hover:scale-[1.02]"
                  />
                  <div className="absolute right-2.5 top-2.5 flex items-center gap-1">
                    {Boolean((asset.exif as Record<string, unknown> | undefined)?.needs_review) && (
                      <span className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-medium text-amber-800">
                        Needs review
                      </span>
                    )}
                    <StatusBadge status={asset.analysis_status} />
                  </div>
                </div>
                <div className="flex flex-1 flex-col gap-1.5 p-3.5">
                  <p className="truncate text-sm font-medium text-neutral-900">
                    {asset.filename}
                  </p>
                  <p className="line-clamp-2 text-xs text-neutral-500">
                    {asset.ai_description || "Awaiting multimodal analysis..."}
                  </p>
                  {asset.ai_tags && asset.ai_tags.length > 0 && (
                    <div className="mt-auto flex flex-wrap gap-1 pt-2">
                      {asset.ai_tags.slice(0, 3).map((t) => (
                        <span
                          key={t}
                          className="rounded-md border border-neutral-200 bg-neutral-50 px-1.5 py-0.5 text-[10px] text-neutral-600"
                        >
                          #{t}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Detail Drawer */}
      {selected && (
        <div className="fixed inset-y-0 right-0 z-50 flex w-full max-w-lg flex-col border-l border-neutral-200 bg-white shadow-2xl">
          <div className="flex items-center justify-between border-b border-neutral-200 px-5 py-4">
            <div className="min-w-0">
              <h2 className="truncate text-base font-semibold text-neutral-900">
                {selected.filename}
              </h2>
              <p className="text-xs text-neutral-500">
                {selected.kind} · {(selected.file_size / 1024).toFixed(1)} KB
                {selected.width && selected.height
                  ? ` · ${selected.width}×${selected.height}px`
                  : ""}
              </p>
            </div>
            <button
              type="button"
              onClick={() => setSelectedId(null)}
              className="rounded-lg p-1.5 text-neutral-500 hover:bg-neutral-100"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          <div className="flex-1 space-y-5 overflow-y-auto p-5">
            <div className="overflow-hidden rounded-xl border border-neutral-200 bg-neutral-50">
              <AuthMediaThumb
                url={selected.file_url}
                alt={selected.alt_text || selected.filename}
                kind={selected.kind}
                className="max-h-64 w-full"
              />
            </div>

            {selected.dominant_colors && selected.dominant_colors.length > 0 && (
              <div>
                <p className="mb-1.5 text-xs font-medium text-neutral-500">
                  Dominant Colors
                </p>
                <div className="flex items-center gap-2">
                  {selected.dominant_colors.map((hex) => (
                    <div key={hex} className="flex items-center gap-1.5">
                      <span
                        className="h-5 w-5 rounded-full border border-neutral-200"
                        style={{ backgroundColor: hex }}
                      />
                      <span className="text-[11px] font-mono text-neutral-600">
                        {hex}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {selected.ai_objects && selected.ai_objects.length > 0 && (
              <div>
                <p className="mb-1.5 text-xs font-medium text-neutral-500">
                  Detected Objects
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {selected.ai_objects.map((o) => (
                    <span
                      key={o}
                      className="rounded-full border border-brand-200 bg-brand-50 px-2.5 py-0.5 text-xs text-brand-700"
                    >
                      {o}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {selected.exif && Object.keys(selected.exif).length > 0 && (
              <div className="rounded-xl border border-neutral-200 bg-neutral-50 p-3">
                <p className="mb-1 text-xs font-medium text-neutral-700">
                  EXIF Summary (GPS Stripped)
                </p>
                <div className="grid grid-cols-2 gap-1 text-[11px] text-neutral-600">
                  {Object.entries(selected.exif).map(([k, v]) => (
                    <div key={k} className="truncate">
                      <span className="font-medium">{k}:</span> {String(v)}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Human Review Editable Metadata */}
            <div className="space-y-3 rounded-xl border border-neutral-200 p-4">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-neutral-800">
                  <Sparkles className="h-3.5 w-3.5 text-brand-600" />
                  AI Metadata (Human Review)
                </span>
                <div className="flex items-center gap-1.5">
                  {Boolean((selected.exif as Record<string, unknown> | undefined)?.needs_review) && (
                    <span className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-medium text-amber-800">
                      Needs review
                    </span>
                  )}
                  <StatusBadge status={selected.analysis_status} />
                </div>
              </div>

              {(() => {
                const lineEstimate = Math.max(
                  editDesc.split("\n").length,
                  Math.ceil(editDesc.length / 60)
                );
                const isLongSummary = lineEstimate > 8;
                const rows = showFullSummary
                  ? Math.min(20, Math.max(8, lineEstimate))
                  : Math.min(8, Math.max(3, lineEstimate));
                return (
                  <div>
                    <div className="flex items-center justify-between">
                      <label className="text-xs font-medium text-neutral-600">
                        {selected.kind === "document" ? "Summary" : "Description"}
                      </label>
                      <span className="text-[11px] text-neutral-400">
                        {editDesc.length} chars
                      </span>
                    </div>
                    <textarea
                      rows={rows}
                      value={editDesc}
                      onChange={(e) => setEditDesc(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-neutral-200 px-3 py-1.5 text-xs leading-relaxed"
                    />
                    {isLongSummary && (
                      <button
                        type="button"
                        onClick={() => setShowFullSummary((v) => !v)}
                        className="mt-1 text-[11px] font-medium text-brand-600 hover:underline"
                      >
                        {showFullSummary ? "Show less" : "Show more"}
                      </button>
                    )}
                  </div>
                );
              })()}
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-xs font-medium text-neutral-600">
                    Category
                  </label>
                  <input
                    type="text"
                    value={editCategory}
                    onChange={(e) => setEditCategory(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-neutral-200 px-3 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="text-xs font-medium text-neutral-600">
                    Alt Text
                  </label>
                  <input
                    type="text"
                    value={editAlt}
                    onChange={(e) => setEditAlt(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-neutral-200 px-3 py-1.5 text-xs"
                  />
                </div>
              </div>
              <div>
                <label className="text-xs font-medium text-neutral-600">
                  Tags (comma-separated)
                </label>
                <input
                  type="text"
                  value={editTags}
                  onChange={(e) => setEditTags(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-neutral-200 px-3 py-1.5 text-xs"
                />
              </div>
              {selected.kind === "document" ? (
                <details className="rounded-lg border border-neutral-200 bg-neutral-50/50 px-3 py-2">
                  <summary className="cursor-pointer text-xs font-medium text-neutral-700">
                    Extracted text
                  </summary>
                  <textarea
                    rows={4}
                    value={editOcr}
                    onChange={(e) => setEditOcr(e.target.value)}
                    className="mt-2 w-full rounded-lg border border-neutral-200 bg-white px-3 py-1.5 text-xs"
                  />
                </details>
              ) : (
                <div>
                  <label className="text-xs font-medium text-neutral-600">
                    OCR Text
                  </label>
                  <textarea
                    rows={3}
                    value={editOcr}
                    onChange={(e) => setEditOcr(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-neutral-200 px-3 py-1.5 text-xs"
                  />
                </div>
              )}
              <div className="flex items-center justify-between pt-1">
                <button
                  type="button"
                  onClick={() => reanalyzeMut.mutate(selected.id)}
                  disabled={reanalyzeMut.isPending}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-neutral-200 px-3 py-1.5 text-xs font-medium text-neutral-700 hover:bg-neutral-50"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  {selected.analysis_status === "failed" ? "Retry analysis" : "Re-analyze"}
                </button>
                <button
                  type="button"
                  onClick={() => saveMut.mutate()}
                  disabled={saveMut.isPending}
                  className="rounded-lg bg-brand-600 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-brand-700"
                >
                  {saveMut.isPending ? "Saving..." : "Save Review"}
                </button>
              </div>
            </div>

            {/* Use as Cover */}
            {selected.kind === "image" && (
              <div className="space-y-2 rounded-xl border border-neutral-200 p-4">
                <p className="text-xs font-semibold text-neutral-800">
                  Use as Article Cover
                </p>
                <div className="flex gap-2">
                  <select
                    value={coverContentId}
                    onChange={(e) => setCoverContentId(e.target.value)}
                    className="min-w-0 flex-1 rounded-lg border border-neutral-200 px-2.5 py-1.5 text-xs"
                  >
                    <option value="">Select an article...</option>
                    {(myArticles?.items ?? []).map((art) => (
                      <option key={art.id} value={art.id}>
                        {art.title}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    disabled={!coverContentId || coverMut.isPending}
                    onClick={() => coverMut.mutate()}
                    className="rounded-lg bg-brand-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-brand-700 disabled:opacity-50"
                  >
                    Use as cover
                  </button>
                </div>
                {coverMessage && (
                  <p className="text-xs text-emerald-700">{coverMessage}</p>
                )}
              </div>
            )}

            {/* Similar Images */}
            {similarData && similarData.items.length > 0 && (
              <div>
                <p className="mb-2 text-xs font-semibold text-neutral-800">
                  Similar Images
                </p>
                <div className="grid grid-cols-3 gap-2">
                  {similarData.items.map((sim) => (
                    <button
                      key={sim.id}
                      type="button"
                      onClick={() => setSelectedId(sim.id)}
                      className="overflow-hidden rounded-lg border border-neutral-200 hover:border-brand-600"
                    >
                      <AuthMediaThumb
                        url={sim.thumbnail_url || sim.file_url}
                        alt={sim.filename}
                        kind={sim.kind}
                        className="aspect-square w-full"
                      />
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Two-step Delete Footer */}
          <div className="flex items-center justify-end gap-2 border-t border-neutral-200 px-5 py-3.5">
            {confirmDelete ? (
              <>
                <button
                  type="button"
                  onClick={() => deleteMut.mutate(selected.id)}
                  disabled={deleteMut.isPending}
                  className="rounded-lg bg-red-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-red-700"
                >
                  Confirm Delete
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmDelete(false)}
                  className="rounded-lg border border-neutral-200 px-3 py-1.5 text-xs font-medium text-neutral-600"
                >
                  Cancel
                </button>
              </>
            ) : (
              <button
                type="button"
                onClick={() => setConfirmDelete(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-neutral-200 px-3 py-1.5 text-xs font-medium text-neutral-600 hover:border-red-300 hover:text-red-600"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Delete
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
