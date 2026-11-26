"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import DOMPurify from "isomorphic-dompurify";
import parse from "html-react-parser";
import {
  ArrowLeft,
  ArrowRight,
  Check,
  Clock,
  Copy,
  Eye,
  Moon,
  Share2,
  Sun,
  Type,
  Volume2,
  VolumeX,
} from "lucide-react";
import { publicApi } from "@/lib/api-client";
import type { PublicArticleDetail } from "@/types/public";
import { AiSummaryBox } from "@/components/public/AiSummaryBox";
import { AskArticlePanel } from "@/components/public/AskArticlePanel";
import { ReadingProgress } from "@/components/public/ReadingProgress";
import { RelatedArticles } from "@/components/public/RelatedArticles";
import { TableOfContents, type TocHeading } from "@/components/public/TableOfContents";
import { CoverImage } from "@/components/ui/CoverImage";

const LISTEN_LANGUAGES: Array<{ label: string; langCode: string }> = [
  { label: "English", langCode: "en-US" },
  { label: "Tamil", langCode: "ta-IN" },
  { label: "Spanish", langCode: "es-ES" },
  { label: "French", langCode: "fr-FR" },
  { label: "German", langCode: "de-DE" },
  { label: "Hindi", langCode: "hi-IN" },
  { label: "Japanese", langCode: "ja-JP" },
];

function injectHeadingIds(html: string): { html: string; headings: TocHeading[] } {
  const headings: TocHeading[] = [];
  let idx = 0;
  const processed = html.replace(/<(h[23])([^>]*)>(.*?)<\/\1>/gi, (_, tag, attrs, inner) => {
    idx += 1;
    const text = inner.replace(/<[^>]+>/g, "").trim();
    const id = `sec-${idx}-${text
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "")}`;
    headings.push({ id, text, level: tag.toLowerCase() === "h3" ? 3 : 2 });
    return `<${tag}${attrs} id="${id}">${inner}</${tag}>`;
  });
  return { html: processed, headings };
}

export function ArticleReaderClient({ article }: { article: PublicArticleDetail }) {
  const [darkMode, setDarkMode] = useState(false);
  const [fontSize, setFontSize] = useState<"base" | "lg" | "xl">("lg");
  const [copied, setCopied] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [listenLang, setListenLang] = useState("English");
  const [translatingAudio, setTranslatingAudio] = useState(false);
  const [audioUrlCache, setAudioUrlCache] = useState<Record<string, string>>({});
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioCacheRef = useRef<Record<string, string>>({});
  const [views, setViews] = useState(article.view_count);

  const { html: bodyWithIds, headings } = useMemo(
    () => injectHeadingIds(article.body_html),
    [article.body_html]
  );

  const renderedBody = useMemo(
    () => parse(DOMPurify.sanitize(bodyWithIds)),
    [bodyWithIds]
  );

  useEffect(() => {
    publicApi
      .recordView(article.slug)
      .then((res) => setViews(res.view_count))
      .catch(() => {});
  }, [article.slug]);

  useEffect(() => {
    audioCacheRef.current = audioUrlCache;
  }, [audioUrlCache]);

  useEffect(() => {
    return () => {
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current = null;
      }
      Object.values(audioCacheRef.current).forEach((url) =>
        URL.revokeObjectURL(url)
      );
    };
  }, []);

  const handleCopyLink = async () => {
    if (typeof window !== "undefined") {
      await navigator.clipboard.writeText(window.location.href);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const stopPlayback = () => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    setSpeaking(false);
    setTranslatingAudio(false);
  };

  const playAudioUrl = (url: string) => {
    stopPlayback();
    const audio = new Audio(url);
    audioRef.current = audio;
    audio.onended = () => {
      setSpeaking(false);
      audioRef.current = null;
    };
    audio.onerror = () => {
      setSpeaking(false);
      audioRef.current = null;
    };
    setSpeaking(true);
    audio.play().catch(() => {
      setSpeaking(false);
      audioRef.current = null;
    });
  };

  const speakEnglishBrowser = () => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return false;
    const plain = article.body_html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
    const utter = new SpeechSynthesisUtterance(`${article.title}. ${plain}`);
    utter.lang = "en-US";
    utter.onend = () => setSpeaking(false);
    utter.onerror = () => setSpeaking(false);
    setSpeaking(true);
    window.speechSynthesis.speak(utter);
    return true;
  };

  const handleListen = async () => {
    if (speaking || translatingAudio) {
      stopPlayback();
      return;
    }

    if (listenLang === "English" && speakEnglishBrowser()) {
      return;
    }

    const cachedUrl = audioUrlCache[listenLang];
    if (cachedUrl) {
      playAudioUrl(cachedUrl);
      return;
    }

    setTranslatingAudio(true);
    try {
      const blob = await publicApi.listenAudio(article.slug, listenLang);
      const url = URL.createObjectURL(blob);
      setAudioUrlCache((prev) => ({ ...prev, [listenLang]: url }));
      playAudioUrl(url);
    } catch {
      setTranslatingAudio(false);
      if (listenLang === "English") {
        speakEnglishBrowser();
      }
    } finally {
      setTranslatingAudio(false);
    }
  };

  const bodySizeClass =
    fontSize === "base" ? "text-base" : fontSize === "xl" ? "text-xl" : "text-lg";

  const publishedStr = article.published_at
    ? new Date(article.published_at).toLocaleDateString("en-US", {
        month: "long",
        day: "numeric",
        year: "numeric",
      })
    : "";

  return (
    <div
      className={`min-h-screen transition-colors ${
        darkMode ? "bg-neutral-950 text-neutral-100" : "bg-white text-neutral-900"
      }`}
    >
      <ReadingProgress />

      <div className="max-w-6xl mx-auto px-4 sm:px-6 py-10">
        <div className="flex flex-col lg:flex-row justify-center gap-10 items-start">
          <article className="w-full max-w-[700px] mx-auto lg:mx-0 space-y-6">
            <nav className="flex items-center gap-2 text-xs text-neutral-400">
              <Link href="/" className="hover:text-brand-600 transition">
                Home
              </Link>
              <span>/</span>
              {article.category_name ? (
                <Link
                  href={`/category/${article.category_slug}`}
                  className="hover:text-brand-600 transition"
                >
                  {article.category_name}
                </Link>
              ) : (
                <Link href="/articles" className="hover:text-brand-600 transition">
                  Articles
                </Link>
              )}
            </nav>

            <header className="space-y-3">
              <h1 className="text-3xl sm:text-4xl font-semibold tracking-tight leading-tight">
                {article.title}
              </h1>
              {article.subtitle && (
                <p className="text-lg opacity-75 leading-relaxed">{article.subtitle}</p>
              )}

              <div className="flex flex-wrap items-center gap-4 text-xs opacity-70 pt-1">
                <span>
                  By <strong>{article.author_name}</strong>
                </span>
                {publishedStr && <span>{publishedStr}</span>}
                <span className="inline-flex items-center gap-1">
                  <Clock className="w-3.5 h-3.5" /> {article.read_time_minutes} min read
                </span>
                <span className="inline-flex items-center gap-1">
                  <Eye className="w-3.5 h-3.5" /> {views} views
                </span>
              </div>

              {article.tags.length > 0 && (
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {article.tags.map((t) => (
                    <Link
                      key={t}
                      href={`/tag/${encodeURIComponent(t)}`}
                      className="text-[11px] px-2.5 py-0.5 rounded-full border border-brand-200 bg-brand-50 text-brand-700 hover:bg-brand-100 transition"
                    >
                      #{t}
                    </Link>
                  ))}
                </div>
              )}
            </header>

            <div className="flex flex-wrap items-center justify-between gap-2 py-2.5 px-3.5 rounded-xl border border-neutral-200 bg-neutral-50 text-neutral-700 text-xs">
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setDarkMode(!darkMode)}
                  className="px-2.5 py-1 rounded-lg border border-neutral-200 bg-white hover:bg-brand-50 hover:text-brand-600 inline-flex items-center gap-1.5 transition"
                >
                  {darkMode ? <Sun className="w-3.5 h-3.5" /> : <Moon className="w-3.5 h-3.5" />}
                  {darkMode ? "Light" : "Dark"}
                </button>

                <button
                  type="button"
                  onClick={() =>
                    setFontSize((prev) =>
                      prev === "base" ? "lg" : prev === "lg" ? "xl" : "base"
                    )
                  }
                  className="px-2.5 py-1 rounded-lg border border-neutral-200 bg-white hover:bg-brand-50 hover:text-brand-600 inline-flex items-center gap-1.5 transition"
                >
                  <Type className="w-3.5 h-3.5" />
                  Size: {fontSize.toUpperCase()}
                </button>

                <div className="inline-flex items-center gap-1.5">
                  <select
                    aria-label="Listen language"
                    value={listenLang}
                    onChange={(e) => {
                      const nextLang = e.target.value;
                      setListenLang(nextLang);
                      if (speaking) {
                        stopPlayback();
                      }
                    }}
                    disabled={translatingAudio}
                    className="px-2 py-1 rounded-lg border border-neutral-200 bg-white text-neutral-700 text-xs focus:border-brand-600 focus:outline-none"
                  >
                    {LISTEN_LANGUAGES.map((l) => (
                      <option key={l.label} value={l.label}>
                        {l.label}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    onClick={handleListen}
                    className="px-2.5 py-1 rounded-lg border border-neutral-200 bg-white hover:bg-brand-50 hover:text-brand-600 inline-flex items-center gap-1.5 transition"
                  >
                    {speaking ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5" />}
                    {translatingAudio ? "Translating..." : speaking ? "Stop" : "Listen"}
                  </button>
                </div>
              </div>

              <button
                type="button"
                onClick={handleCopyLink}
                className="px-2.5 py-1 rounded-lg border border-neutral-200 bg-white hover:bg-brand-50 hover:text-brand-600 inline-flex items-center gap-1.5 transition"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                {copied ? "Copied" : "Copy link"}
              </button>
            </div>

            {article.cover_image_url && (
              <figure className="rounded-2xl border border-neutral-200 overflow-hidden bg-neutral-100">
                <CoverImage
                  src={
                    article.cover_image_srcset?.["1600w"] ??
                    article.cover_image_url
                  }
                  alt={article.cover_image_alt || article.title}
                  blurDataURL={article.cover_image_blur}
                  aspect="21/9"
                  priority
                  categorySlug={article.category_slug}
                  sizes="(max-width: 768px) 100vw, 700px"
                />
                {(article.cover_image_credit ||
                  article.cover_image_caption ||
                  article.cover_image_alt) && (
                  <figcaption className="px-4 py-2.5 text-xs bg-neutral-50 text-neutral-500 border-t border-neutral-200 flex flex-wrap items-center justify-between gap-2">
                    <span>
                      {article.cover_image_caption || article.cover_image_alt}
                    </span>
                    {article.cover_image_credit && (
                      <span className="text-neutral-400">
                        Credit: {article.cover_image_credit}
                      </span>
                    )}
                  </figcaption>
                )}
              </figure>
            )}

            <AiSummaryBox slug={article.slug} bullets={article.ai_summary_bullets} />

            <div
              className={`article-prose ${bodySizeClass} leading-relaxed space-y-4 [&_h2]:text-2xl [&_h2]:font-semibold [&_h2]:mt-8 [&_h2]:mb-3 [&_h3]:text-xl [&_h3]:font-semibold [&_h3]:mt-6 [&_h3]:mb-2 [&_p]:leading-relaxed [&_blockquote]:border-l-2 [&_blockquote]:border-brand-600 [&_blockquote]:pl-4 [&_blockquote]:italic [&_blockquote]:my-6 [&_ul]:list-disc [&_ul]:pl-6 [&_ul]:space-y-1.5`}
            >
              {renderedBody}
            </div>

            <div className="rounded-2xl border border-neutral-200 bg-neutral-50 text-neutral-900 p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <div className="text-xs text-neutral-400">Written By</div>
                <div className="font-semibold text-base">{article.author_name}</div>
                <p className="text-xs text-neutral-500 mt-0.5">
                  Published after human editorial verification.
                </p>
              </div>
              <div className="flex items-center gap-2">
                <a
                  href={`https://twitter.com/intent/tweet?text=${encodeURIComponent(article.title)}`}
                  target="_blank"
                  rel="noreferrer"
                  className="px-3.5 py-2 rounded-xl border border-neutral-200 bg-white hover:bg-neutral-100 text-xs font-medium inline-flex items-center gap-1.5 transition"
                >
                  <Share2 className="w-3.5 h-3.5" /> Share
                </a>
                <button
                  type="button"
                  onClick={handleCopyLink}
                  className="px-3.5 py-2 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-xs font-medium inline-flex items-center gap-1.5 transition"
                >
                  {copied ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                  {copied ? "Copied" : "Copy Link"}
                </button>
              </div>
            </div>

            {(article.prev_article || article.next_article) && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
                {article.prev_article ? (
                  <Link
                    href={`/articles/${article.prev_article.slug}`}
                    className="rounded-2xl border border-neutral-200 p-4 bg-white text-neutral-900 hover:border-brand-300 transition"
                  >
                    <span className="text-xs text-neutral-400 flex items-center gap-1">
                      <ArrowLeft className="w-3 h-3" /> Previous
                    </span>
                    <div className="font-medium text-sm mt-1 line-clamp-1">
                      {article.prev_article.title}
                    </div>
                  </Link>
                ) : (
                  <div />
                )}
                {article.next_article && (
                  <Link
                    href={`/articles/${article.next_article.slug}`}
                    className="rounded-2xl border border-neutral-200 p-4 bg-white text-neutral-900 hover:border-brand-300 transition text-right"
                  >
                    <span className="text-xs text-neutral-400 inline-flex items-center gap-1">
                      Next <ArrowRight className="w-3 h-3" />
                    </span>
                    <div className="font-medium text-sm mt-1 line-clamp-1">
                      {article.next_article.title}
                    </div>
                  </Link>
                )}
              </div>
            )}

            <RelatedArticles articles={article.related_articles} />
          </article>

          <aside className="w-full lg:w-72 shrink-0 lg:sticky lg:top-24 space-y-5 pb-12 lg:pb-0">
            <TableOfContents headings={headings} />
            <AskArticlePanel slug={article.slug} />
          </aside>
        </div>
      </div>
    </div>
  );
}
