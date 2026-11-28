"use client";

import React, { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { EditorContent, useEditor } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import { ArrowLeft, Check, Save, Send, Sparkles } from "lucide-react";
import { aiApi, categoryApi, contentApi } from "@/lib/api-client";
import { useAuth } from "@/lib/auth";
import { CoverImage } from "@/components/ui/CoverImage";
import { CoverImageCard } from "@/components/editor/CoverImageCard";

export default function ContentEditorPage() {
  const params = useParams<{ id: string }>();
  const id = params?.id || "new";
  const isNew = id === "new";
  const router = useRouter();
  const queryClient = useQueryClient();
  const { canEdit, isUser, isAdmin } = useAuth();

  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [coverUrl, setCoverUrl] = useState<string | null>(null);
  const [coverBlur, setCoverBlur] = useState<string | null>(null);
  const [coverAlt, setCoverAlt] = useState("");
  const [coverCredit, setCoverCredit] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [tagsStr, setTagsStr] = useState("");
  const [status, setStatus] = useState("draft");
  const [savedOk, setSavedOk] = useState(false);

  const [aiTopic, setAiTopic] = useState("");
  const [aiLoading, setAiLoading] = useState(false);
  const [aiError, setAiError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const editor = useEditor({
    extensions: [StarterKit],
    content: "<p>Start writing or generate an AI draft from the panel...</p>",
    editable: canEdit,
    immediatelyRender: false,
  });

  const { data: article } = useQuery({
    queryKey: ["content-item", id],
    queryFn: () => contentApi.get(id),
    enabled: !isNew,
  });

  const { data: categories = [] } = useQuery({
    queryKey: ["categories"],
    queryFn: categoryApi.list,
  });

  useEffect(() => {
    if (article && editor) {
      setTitle(article.title);
      setSummary(article.summary || "");
      setCoverUrl(article.cover_image_url || null);
      setCoverBlur(article.cover_image_blur || null);
      setCoverAlt(article.cover_image_alt || "");
      setCoverCredit(article.cover_image_credit || "");
      setCategoryId(article.category_id || "");
      setTagsStr(article.tags.join(", "));
      setStatus(article.status);
      editor.commands.setContent(article.body_html || "<p></p>");
    }
  }, [article, editor]);

  const saveMut = useMutation({
    mutationFn: async () => {
      const body_html = editor?.getHTML() || "";
      const tags = tagsStr
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean);

      if (isNew) {
        return contentApi.create({
          title,
          body_html,
          summary,
          cover_image_alt: coverAlt || undefined,
          cover_image_credit: coverCredit || undefined,
          category_id: categoryId || undefined,
          tags,
        });
      }
      return contentApi.update(id, {
        title,
        body_html,
        summary,
        cover_image_alt: coverAlt,
        cover_image_credit: coverCredit,
        category_id: categoryId || undefined,
        tags,
      });
    },
    onSuccess: (created) => {
      setSavedOk(true);
      setTimeout(() => setSavedOk(false), 2000);
      queryClient.invalidateQueries({ queryKey: ["content-list"] });
      if (isNew) {
        router.replace(`/content/${created.id}`);
      }
    },
  });

  const submitMut = useMutation({
    mutationFn: () => contentApi.submit(id),
    onSuccess: (updated) => {
      setStatus(updated.status);
      queryClient.invalidateQueries({ queryKey: ["content-list"] });
      queryClient.invalidateQueries({ queryKey: ["pending-approvals"] });
    },
  });

  const publishMut = useMutation({
    mutationFn: () =>
      contentApi.publish(id, {
        cover_image_alt: coverAlt.trim() || undefined,
        cover_image_credit: coverCredit.trim() || undefined,
      }),
    onSuccess: (updated) => {
      setActionError(null);
      setStatus(updated.status);
      queryClient.invalidateQueries({ queryKey: ["content-list"] });
    },
    onError: (err: unknown) => {
      const data = (
        err as { response?: { data?: { message?: string; detail?: string } } }
      )?.response?.data;
      setActionError(
        data?.message ||
          data?.detail ||
          "Failed to publish. If you added alt text, click Save Draft first."
      );
    },
  });

  const unpublishMut = useMutation({
    mutationFn: () => contentApi.unpublish(id),
    onSuccess: (updated) => {
      setActionError(null);
      setStatus(updated.status);
      queryClient.invalidateQueries({ queryKey: ["content-list"] });
    },
    onError: (err: unknown) => {
      const data = (
        err as { response?: { data?: { message?: string; detail?: string } } }
      )?.response?.data;
      setActionError(data?.message || data?.detail || "Failed to unpublish.");
    },
  });

  const handleGenerateDraft = async () => {
    if (!aiTopic.trim()) return;
    setAiLoading(true);
    setAiError(null);
    try {
      const res = await aiApi.generateDraft({
        topic: aiTopic,
        category_id: categoryId || undefined,
        save_as_draft: false,
      });
      setTitle(res.draft.title);
      setSummary(res.draft.summary);
      setTagsStr(res.draft.tags.join(", "));
      if (!categoryId && res.draft.suggested_category) {
        const suggested = categories.find(
          (category) =>
            category.name.toLowerCase() === res.draft.suggested_category?.toLowerCase() ||
            category.slug.toLowerCase() === res.draft.suggested_category?.toLowerCase(),
        );
        setCategoryId(suggested?.id ?? "");
      }
      editor?.commands.setContent(res.draft.body_html);
      if (res.model_used.endsWith("-fallback")) {
        setAiError(
          `Gemini API unavailable (${res.model_used}); loaded offline template instead.`
        );
      }
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { message?: string } } })?.response?.data
          ?.message || "AI draft generation failed";
      setAiError(msg);
    } finally {
      setAiLoading(false);
    }
  };

  const handleUploadCover = async (
    file: File,
    onProgress: (pct: number) => void
  ) => {
    let targetId = id;
    if (isNew) {
      const created = await contentApi.create({
        title: title.trim() || "Untitled Draft",
        body_html: editor?.getHTML() || "<p></p>",
        summary: summary || undefined,
        category_id: categoryId || undefined,
      });
      targetId = created.id;
    }
    const updated = await contentApi.uploadCover(targetId, file, onProgress);
    setCoverUrl(updated.cover_image_url || null);
    setCoverBlur(updated.cover_image_blur || null);
    setStatus(updated.status);
    queryClient.invalidateQueries({ queryKey: ["content-list"] });
    if (isNew) {
      router.replace(`/content/${targetId}`);
    }
  };

  const handleRemoveCover = async () => {
    if (isNew) {
      setCoverUrl(null);
      setCoverBlur(null);
      setCoverAlt("");
      setCoverCredit("");
      return;
    }
    const updated = await contentApi.removeCover(id);
    setCoverUrl(null);
    setCoverBlur(null);
    setCoverAlt("");
    setCoverCredit("");
    setStatus(updated.status);
    queryClient.invalidateQueries({ queryKey: ["content-list"] });
  };

  const publishBlockedByAlt = Boolean(coverUrl && !coverAlt.trim());

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div className="bg-white rounded-2xl border border-neutral-200 p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <button
            onClick={() => router.push("/content")}
            className="p-2 rounded-xl border border-neutral-200 bg-white hover:bg-neutral-50 text-neutral-600 transition"
          >
            <ArrowLeft className="w-4 h-4" />
          </button>
          {coverUrl && (
            <div className="hidden sm:block w-20 shrink-0 overflow-hidden rounded-xl border border-neutral-200">
              <CoverImage
                src={coverUrl}
                alt={coverAlt || title || "Cover preview"}
                blurDataURL={coverBlur}
                aspect="16/9"
                sizes="80px"
              />
            </div>
          )}
          <div>
            <span className="text-[11px] capitalize px-2.5 py-0.5 rounded-full bg-brand-50 text-brand-700 border border-brand-200 font-medium">
              {status.replace("_", " ")}
            </span>
            <h1 className="text-xl font-semibold text-neutral-900 mt-1">
              {isNew ? "New Article" : title || "Untitled"}
            </h1>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          {canEdit && (
            <button
              onClick={() => saveMut.mutate()}
              disabled={saveMut.isPending || !title.trim()}
              className="px-4 py-2 rounded-xl border border-neutral-200 bg-white hover:bg-neutral-50 text-neutral-700 text-sm font-medium flex items-center gap-2 disabled:opacity-50 transition"
            >
              {savedOk ? (
                <Check className="w-4 h-4 text-emerald-600" />
              ) : (
                <Save className="w-4 h-4 text-neutral-500" />
              )}
              {savedOk ? "Saved" : "Save Draft"}
            </button>
          )}
          {canEdit && !isNew && status === "draft" && (
            <button
              onClick={() => submitMut.mutate()}
              disabled={submitMut.isPending}
              className="px-4 py-2 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-sm font-medium flex items-center gap-2 disabled:opacity-50 transition"
            >
              <Send className="w-4 h-4" />
              Submit for Approval
            </button>
          )}
          {(isUser || isAdmin) && !isNew && status === "approved" && (
            <button
              onClick={() => publishMut.mutate()}
              disabled={publishMut.isPending || publishBlockedByAlt}
              title={
                publishBlockedByAlt
                  ? "Add alt text for the cover image before publishing"
                  : undefined
              }
              className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-medium transition disabled:opacity-50"
            >
              Publish Live
            </button>
          )}
          {(isUser || isAdmin) && !isNew && status === "published" && (
            <button
              onClick={() => unpublishMut.mutate()}
              disabled={unpublishMut.isPending}
              className="px-4 py-2 rounded-xl border border-neutral-200 bg-white hover:bg-neutral-50 text-neutral-700 text-sm font-medium transition disabled:opacity-50"
            >
              Unpublish
            </button>
          )}
        </div>
      </div>

      {actionError && (
        <div
          role="alert"
          className="flex items-center justify-between gap-2 rounded-xl border border-red-200 bg-red-50 p-4 text-xs font-medium text-red-700"
        >
          <span>{actionError}</span>
          <button
            type="button"
            onClick={() => setActionError(null)}
            className="text-red-500 hover:text-red-800"
          >
            Dismiss
          </button>
        </div>
      )}

      {article?.rejection_reason && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-700">
          <strong className="font-semibold">Rejected by Editor:</strong>{" "}
          {article.rejection_reason}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-5">
          <div className="bg-white rounded-2xl border border-neutral-200 p-6 space-y-4">
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              disabled={!canEdit}
              placeholder="Article headline..."
              className="w-full text-2xl font-semibold text-neutral-900 border-b border-neutral-200 pb-3 focus:outline-none focus:border-brand-600 transition placeholder:text-neutral-300"
            />

            {canEdit && editor && (
              <div className="flex flex-wrap gap-1.5 pb-3 border-b border-neutral-100 text-xs font-medium">
                <button
                  type="button"
                  onClick={() => editor.chain().focus().toggleBold().run()}
                  className={`px-2.5 py-1 rounded-lg border transition ${
                    editor.isActive("bold")
                      ? "bg-brand-600 text-white border-brand-600"
                      : "bg-white text-neutral-600 border-neutral-200 hover:bg-neutral-50"
                  }`}
                >
                  B
                </button>
                <button
                  type="button"
                  onClick={() => editor.chain().focus().toggleItalic().run()}
                  className={`px-2.5 py-1 rounded-lg border italic transition ${
                    editor.isActive("italic")
                      ? "bg-brand-600 text-white border-brand-600"
                      : "bg-white text-neutral-600 border-neutral-200 hover:bg-neutral-50"
                  }`}
                >
                  I
                </button>
                <button
                  type="button"
                  onClick={() =>
                    editor.chain().focus().toggleHeading({ level: 2 }).run()
                  }
                  className={`px-2.5 py-1 rounded-lg border transition ${
                    editor.isActive("heading", { level: 2 })
                      ? "bg-brand-600 text-white border-brand-600"
                      : "bg-white text-neutral-600 border-neutral-200 hover:bg-neutral-50"
                  }`}
                >
                  H2
                </button>
                <button
                  type="button"
                  onClick={() => editor.chain().focus().toggleBulletList().run()}
                  className={`px-2.5 py-1 rounded-lg border transition ${
                    editor.isActive("bulletList")
                      ? "bg-brand-600 text-white border-brand-600"
                      : "bg-white text-neutral-600 border-neutral-200 hover:bg-neutral-50"
                  }`}
                >
                  List
                </button>
              </div>
            )}

            <div className="p-4 rounded-xl bg-neutral-50/70 border border-neutral-100 min-h-[320px]">
              <EditorContent editor={editor} />
            </div>
          </div>

          <CoverImageCard
            title={title}
            summary={summary}
            coverUrl={coverUrl}
            coverBlur={coverBlur}
            altText={coverAlt}
            credit={coverCredit}
            canEdit={canEdit}
            onAltChange={setCoverAlt}
            onCreditChange={setCoverCredit}
            onUploadFile={handleUploadCover}
            onRemoveCover={handleRemoveCover}
          />

          <div className="bg-white rounded-2xl border border-neutral-200 p-6 space-y-4">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-neutral-400">
              Metadata
            </h2>
            <textarea
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              disabled={!canEdit}
              rows={2}
              placeholder="Summary..."
              className="w-full p-3 rounded-xl border border-neutral-200 bg-neutral-50 text-sm focus:bg-white focus:outline-none focus:border-brand-600 transition"
            />
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <select
                value={categoryId}
                onChange={(e) => setCategoryId(e.target.value)}
                disabled={!canEdit}
                className="p-2.5 rounded-xl border border-neutral-200 bg-neutral-50 text-sm text-neutral-700 focus:outline-none focus:border-brand-600"
              >
                <option value="">Select category</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
              <input
                type="text"
                value={tagsStr}
                onChange={(e) => setTagsStr(e.target.value)}
                disabled={!canEdit}
                placeholder="Tags (comma separated)"
                className="p-2.5 rounded-xl border border-neutral-200 bg-neutral-50 text-sm focus:bg-white focus:outline-none focus:border-brand-600"
              />
            </div>
          </div>
        </div>

        <div className="space-y-4">
          <div className="bg-white rounded-2xl border border-neutral-200 p-6 space-y-4">
            <div className="flex items-center gap-2 font-semibold text-sm text-neutral-900">
              <Sparkles className="w-4 h-4 text-brand-600" />
              Gemini AI Draft Assist
            </div>
            <p className="text-xs text-neutral-500 leading-relaxed">
              Generates a structured draft into the editor. Publishing still requires human approval.
            </p>
            <textarea
              value={aiTopic}
              onChange={(e) => setAiTopic(e.target.value)}
              rows={3}
              placeholder="Enter a topic..."
              className="w-full p-3 rounded-xl border border-neutral-200 bg-neutral-50 text-sm focus:bg-white focus:outline-none focus:border-brand-600 transition"
            />
            {aiError && (
              <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs">
                {aiError}
              </div>
            )}
            <button
              type="button"
              onClick={handleGenerateDraft}
              disabled={!canEdit || aiLoading || !aiTopic.trim()}
              className="w-full py-2.5 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-sm font-medium disabled:opacity-50 transition"
            >
              {aiLoading ? "Generating..." : "Generate AI Draft"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
