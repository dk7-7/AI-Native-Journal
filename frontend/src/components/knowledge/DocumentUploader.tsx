"use client";

import React, { useRef, useState } from "react";
import { UploadCloud, FileText, AlertCircle } from "lucide-react";
import { knowledgeApi } from "@/lib/api-client";

interface DocumentUploaderProps {
  onUploaded: () => void;
}

export function DocumentUploader({ onUploaded }: DocumentUploaderProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [visibility, setVisibility] = useState<"private" | "staff" | "public">("private");
  const [error, setError] = useState<string | null>(null);

  async function handleFiles(files: FileList | null) {
    if (!files || files.length === 0) return;
    setError(null);
    setUploading(true);
    try {
      for (const file of Array.from(files)) {
        await knowledgeApi.uploadDocument(file, undefined, visibility);
      }
      onUploaded();
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data
          ?.detail || "Upload failed. Ensure the file is PDF, TXT, or MD.";
      setError(msg);
    } finally {
      setUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  return (
    <div className="rounded-2xl border border-neutral-200 bg-white p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-neutral-900">
            Upload Knowledge Documents
          </h2>
          <p className="text-xs text-neutral-500">
            PDF, TXT, or Markdown up to 20 MB. Indexed automatically for cited Q&amp;A.
          </p>
        </div>

        <select
          value={visibility}
          onChange={(e) =>
            setVisibility(e.target.value as "private" | "staff" | "public")
          }
          className="rounded-xl border border-neutral-200 bg-white px-3 py-1.5 text-xs font-medium text-neutral-700 focus:border-brand-600 focus:outline-none"
        >
          <option value="private">Private (only me)</option>
          <option value="staff">Staff (editors &amp; admin)</option>
          <option value="public">Public library</option>
        </select>
      </div>

      <button
        type="button"
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          handleFiles(e.dataTransfer.files);
        }}
        onClick={() => inputRef.current?.click()}
        className={`w-full cursor-pointer rounded-2xl border-2 border-dashed p-6 text-center transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 ${
          dragging
            ? "border-brand-600 bg-brand-50/60"
            : "border-neutral-200 bg-neutral-50/50 hover:border-brand-300 hover:bg-brand-50/30"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.txt,.md"
          multiple
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
        />
        <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-xl border border-brand-200 bg-brand-50 text-brand-600">
          {uploading ? (
            <FileText className="h-5 w-5 animate-pulse" />
          ) : (
            <UploadCloud className="h-5 w-5" />
          )}
        </div>
        <p className="mt-2.5 text-sm font-medium text-neutral-800">
          {uploading
            ? "Uploading & queuing indexing..."
            : "Drop PDF, TXT, or MD files here, or click to browse"}
        </p>
      </button>

      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
    </div>
  );
}
