"use client";

import React, { useRef, useState } from "react";
import {
  AlertCircle,
  ImagePlus,
  Loader2,
  Sparkles,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { aiApi } from "@/lib/api-client";
import { CoverImage } from "@/components/ui/CoverImage";

const MAX_BYTES = 5 * 1024 * 1024;
const ALLOWED_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);
const MIN_W = 800;
const MIN_H = 450;

interface CoverImageCardProps {
  title: string;
  summary: string;
  coverUrl?: string | null;
  coverBlur?: string | null;
  altText: string;
  credit: string;
  canEdit: boolean;
  onAltChange: (val: string) => void;
  onCreditChange: (val: string) => void;
  onUploadFile: (file: File, onProgress: (pct: number) => void) => Promise<void>;
  onRemoveCover: () => Promise<void>;
}

async function validateImageFileClient(file: File): Promise<string | null> {
  if (!ALLOWED_TYPES.has(file.type)) {
    return "Unsupported format. Please choose a JPG, PNG, or WebP image.";
  }
  if (file.size > MAX_BYTES) {
    return "Image exceeds the 5 MB limit.";
  }
  return new Promise((resolve) => {
    const objUrl = URL.createObjectURL(file);
    const img = new window.Image();
    img.onload = () => {
      URL.revokeObjectURL(objUrl);
      if (img.naturalWidth < MIN_W || img.naturalHeight < MIN_H) {
        resolve(
          `Image is too small (${img.naturalWidth}×${img.naturalHeight}px). Minimum size is ${MIN_W}×${MIN_H}px.`
        );
      } else {
        resolve(null);
      }
    };
    img.onerror = () => {
      URL.revokeObjectURL(objUrl);
      resolve("Could not read image dimensions. Please try another file.");
    };
    img.src = objUrl;
  });
}

export function CoverImageCard({
  title,
  summary,
  coverUrl,
  coverBlur,
  altText,
  credit,
  canEdit,
  onAltChange,
  onCreditChange,
  onUploadFile,
  onRemoveCover,
}: CoverImageCardProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const lastFileRef = useRef<File | null>(null);

  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string>("");
  const [confirmRemove, setConfirmRemove] = useState(false);
  const [removing, setRemoving] = useState(false);

  const [suggestingAlt, setSuggestingAlt] = useState(false);
  const [ideaLoading, setIdeaLoading] = useState(false);
  const [coverIdea, setCoverIdea] = useState<string | null>(null);

  const processFile = async (file: File) => {
    if (!canEdit || uploading) return;
    setError(null);
    setConfirmRemove(false);
    const validationErr = await validateImageFileClient(file);
    if (validationErr) {
      setError(validationErr);
      setStatusMsg(validationErr);
      return;
    }

    lastFileRef.current = file;
    setUploading(true);
    setProgress(10);
    setStatusMsg("Uploading cover image...");
    try {
      await onUploadFile(file, (pct) => setProgress(pct));
      setStatusMsg("Cover image uploaded.");
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { message?: string } } })?.response?.data
          ?.message || "Cover upload failed.";
      setError(msg);
      setStatusMsg(msg);
    } finally {
      setUploading(false);
      setProgress(0);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const f = e.dataTransfer.files?.[0];
    if (f) processFile(f);
  };

  const handlePaste = (e: React.ClipboardEvent) => {
    const items = e.clipboardData?.items;
    if (!items) return;
    for (const item of Array.from(items)) {
      if (item.type.startsWith("image/")) {
        const f = item.getAsFile();
        if (f) {
          processFile(f);
          break;
        }
      }
    }
  };

  const handleSuggestAlt = async () => {
    if (!canEdit || suggestingAlt) return;
    setSuggestingAlt(true);
    setError(null);
    try {
      const res = await aiApi.suggestAlt(lastFileRef.current, title);
      onAltChange(res.alt_text.slice(0, 140));
      setStatusMsg("Alt text suggested.");
    } catch {
      setError("Could not suggest alt text right now.");
    } finally {
      setSuggestingAlt(false);
    }
  };

  const handleCoverIdea = async () => {
    if (!title.trim() || ideaLoading) return;
    setIdeaLoading(true);
    setError(null);
    try {
      const res = await aiApi.coverIdea(title, summary);
      setCoverIdea(res.idea);
    } catch {
      setError("Could not generate a cover idea right now.");
    } finally {
      setIdeaLoading(false);
    }
  };

  const handleRemove = async () => {
    if (!canEdit || removing) return;
    setRemoving(true);
    setError(null);
    try {
      await onRemoveCover();
      lastFileRef.current = null;
      setConfirmRemove(false);
      setStatusMsg("Cover image removed.");
    } catch {
      setError("Could not remove cover image.");
    } finally {
      setRemoving(false);
    }
  };

  const missingAlt = Boolean(coverUrl && !altText.trim());

  return (
    <div
      onPaste={handlePaste}
      className="bg-white rounded-2xl border border-neutral-200 p-6 space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-neutral-400">
          Cover image
        </h2>
        <button
          type="button"
          onClick={handleCoverIdea}
          disabled={!title.trim() || ideaLoading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-brand-200 bg-brand-50 px-2.5 py-1 text-[11px] font-medium text-brand-700 transition hover:bg-brand-100 disabled:opacity-50"
        >
          {ideaLoading ? (
            <Loader2 className="h-3 w-3 animate-spin" />
          ) : (
            <Sparkles className="h-3 w-3" />
          )}
          Generate a cover idea
        </button>
      </div>

      {coverIdea && (
        <div className="rounded-xl border border-brand-200 bg-brand-50/60 px-3.5 py-2.5 text-xs text-brand-900">
          <span className="font-semibold">Cover idea:</span> {coverIdea}
        </div>
      )}

      <input
        ref={fileInputRef}
        type="file"
        accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) processFile(f);
          e.target.value = "";
        }}
      />

      {!coverUrl ? (
        <button
          type="button"
          disabled={!canEdit || uploading}
          onClick={() => fileInputRef.current?.click()}
          onDragOver={(e) => {
            e.preventDefault();
            if (canEdit) setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
          aria-label="Drop an image here or click to browse"
          className={`flex aspect-video w-full flex-col items-center justify-center rounded-xl border-2 border-dashed p-6 text-center transition ${
            dragging
              ? "border-brand-600 bg-brand-50/70"
              : "border-neutral-200 bg-neutral-50/60 hover:border-brand-300 hover:bg-brand-50/30"
          } disabled:cursor-not-allowed disabled:opacity-60`}
        >
          <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-brand-200 bg-brand-50 text-brand-600">
            {uploading ? (
              <Loader2 className="h-5 w-5 animate-spin" />
            ) : (
              <UploadCloud className="h-5 w-5" />
            )}
          </span>
          <span className="mt-3 text-sm font-medium text-neutral-800">
            {uploading ? `Uploading... ${progress}%` : "Drop an image here or click to browse"}
          </span>
          <span className="mt-1 text-xs text-neutral-500">
            JPG, PNG, or WebP, up to 5 MB. Recommended 1600×900.
          </span>
        </button>
      ) : (
        <div className="space-y-3">
          <div className="overflow-hidden rounded-xl border border-neutral-200">
            <CoverImage
              src={coverUrl}
              alt={altText || title || "Article cover preview"}
              blurDataURL={coverBlur}
              aspect="16/9"
              sizes="(min-width: 1024px) 640px, 100vw"
            />
          </div>

          {uploading && (
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-brand-100">
              <div
                className="h-full bg-brand-600 transition-all duration-200"
                style={{ width: `${progress}%` }}
              />
            </div>
          )}

          {canEdit && (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={uploading || removing}
                onClick={() => fileInputRef.current?.click()}
                className="inline-flex items-center gap-1.5 rounded-xl border border-neutral-200 bg-white px-3 py-1.5 text-xs font-medium text-neutral-700 transition hover:border-brand-300 hover:bg-brand-50"
              >
                <ImagePlus className="h-3.5 w-3.5 text-brand-600" />
                Replace
              </button>

              {confirmRemove ? (
                <div className="inline-flex items-center gap-1.5">
                  <button
                    type="button"
                    disabled={removing}
                    onClick={handleRemove}
                    className="inline-flex items-center gap-1 rounded-xl bg-red-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-red-700 disabled:opacity-50"
                  >
                    {removing ? "Removing..." : "Confirm Remove"}
                  </button>
                  <button
                    type="button"
                    onClick={() => setConfirmRemove(false)}
                    className="rounded-xl border border-neutral-200 bg-white px-2.5 py-1.5 text-xs font-medium text-neutral-600 hover:bg-neutral-50"
                  >
                    Cancel
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  disabled={uploading}
                  onClick={() => setConfirmRemove(true)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-neutral-200 bg-white px-3 py-1.5 text-xs font-medium text-neutral-600 transition hover:border-red-300 hover:text-red-600"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Remove
                </button>
              )}
            </div>
          )}

          {/* Required Alt Text */}
          <div className="space-y-1.5 pt-1">
            <div className="flex items-center justify-between gap-2">
              <label
                htmlFor="cover-alt-input"
                className="text-xs font-medium text-neutral-700"
              >
                Alt text <span className="text-red-600">*</span>
              </label>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleSuggestAlt}
                  disabled={!canEdit || suggestingAlt}
                  className="inline-flex items-center gap-1 rounded-lg border border-brand-200 bg-brand-50 px-2 py-0.5 text-[11px] font-medium text-brand-700 hover:bg-brand-100 disabled:opacity-50"
                >
                  {suggestingAlt ? (
                    <Loader2 className="h-3 w-3 animate-spin" />
                  ) : (
                    <Sparkles className="h-3 w-3" />
                  )}
                  Suggest alt text
                </button>
                <span className="text-[11px] text-neutral-400">
                  {altText.length}/140
                </span>
              </div>
            </div>
            <input
              id="cover-alt-input"
              type="text"
              maxLength={140}
              value={altText}
              disabled={!canEdit}
              onChange={(e) => onAltChange(e.target.value.slice(0, 140))}
              placeholder="Describe the cover image for screen readers..."
              className="w-full rounded-xl border border-neutral-200 bg-neutral-50 px-3 py-2 text-sm text-neutral-900 focus:border-brand-600 focus:bg-white focus:outline-none"
            />
            {missingAlt && (
              <p className="text-xs font-medium text-brand-700">
                Add alt text so everyone can understand this image.
              </p>
            )}
          </div>

          {/* Optional Photo Credit */}
          <div className="space-y-1">
            <label
              htmlFor="cover-credit-input"
              className="block text-xs font-medium text-neutral-700"
            >
              Photo credit (optional)
            </label>
            <input
              id="cover-credit-input"
              type="text"
              maxLength={120}
              value={credit}
              disabled={!canEdit}
              onChange={(e) => onCreditChange(e.target.value.slice(0, 120))}
              placeholder="e.g., Photo by Alex Rivera"
              className="w-full rounded-xl border border-neutral-200 bg-neutral-50 px-3 py-2 text-sm text-neutral-900 focus:border-brand-600 focus:bg-white focus:outline-none"
            />
          </div>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700"
        >
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div aria-live="polite" className="sr-only">
        {statusMsg}
      </div>
    </div>
  );
}
