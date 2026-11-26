import React from "react";
import Link from "next/link";
import { Clock, User } from "lucide-react";
import { CoverImage } from "@/components/ui/CoverImage";
import type { PublicArticleCard } from "@/types/public";

interface ArticleCardProps {
  article: PublicArticleCard;
  layout?: "grid" | "list";
  priority?: boolean;
}

export function ArticleCard({
  article,
  layout = "grid",
  priority = false,
}: ArticleCardProps) {
  const dateStr = article.published_at
    ? new Date(article.published_at).toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
      })
    : "";

  const isList = layout === "list";

  return (
    <article
      className={`group rounded-xl border border-neutral-200 bg-white shadow-xs transition-all duration-200 hover:-translate-y-0.5 hover:border-brand-300 hover:shadow-md overflow-hidden flex ${
        isList ? "flex-col sm:flex-row" : "flex-col"
      }`}
    >
      <Link
        href={`/articles/${article.slug}`}
        className={`block shrink-0 overflow-hidden ${
          isList
            ? "sm:w-44 border-b sm:border-b-0 sm:border-r border-neutral-100"
            : "border-b border-neutral-100"
        }`}
      >
        <CoverImage
          src={article.cover_image_srcset?.["800w"] ?? article.cover_image_url}
          alt={article.cover_image_alt || article.title}
          blurDataURL={article.cover_image_blur}
          aspect={isList ? "4/3" : "16/9"}
          priority={priority}
          hoverZoom
          compactFallback={isList}
          categorySlug={article.category_slug}
          sizes={
            isList
              ? "(max-width: 640px) 100vw, 176px"
              : "(max-width: 768px) 100vw, (max-width: 1200px) 50vw, 33vw"
          }
          className="h-full"
        />
      </Link>

      <div className="flex flex-1 flex-col justify-between space-y-3 p-5">
        <div className="space-y-2">
          {article.category_name && article.category_slug && (
            <Link
              href={`/articles?category=${encodeURIComponent(article.category_slug)}`}
              className="inline-block rounded-full border border-brand-200 bg-brand-50 px-2.5 py-0.5 text-[11px] font-medium text-brand-600 hover:bg-brand-100"
            >
              {article.category_name}
            </Link>
          )}
          <Link href={`/articles/${article.slug}`} className="block">
            <h3 className="line-clamp-2 text-base font-semibold leading-snug text-neutral-900 transition-colors group-hover:text-brand-600">
              {article.title}
            </h3>
          </Link>
          <p className="line-clamp-2 text-xs leading-relaxed text-neutral-600">
            {article.summary || article.subtitle || "Read the full article."}
          </p>

          {article.tags && article.tags.length > 0 && (
            <div className="flex flex-wrap gap-1.5 pt-1">
              {article.tags.slice(0, 3).map((tag) => (
                <Link
                  key={tag}
                  href={`/articles?tag=${encodeURIComponent(tag)}`}
                  className="rounded-md border border-neutral-200 bg-neutral-50 px-2 py-0.5 text-[10px] font-medium text-neutral-600 hover:border-brand-200 hover:text-brand-600"
                >
                  #{tag}
                </Link>
              ))}
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-neutral-100 pt-3 text-[11px] text-neutral-500">
          <div className="flex items-center gap-2 truncate">
            <span className="inline-flex items-center gap-1 truncate text-neutral-700">
              <User className="h-3 w-3 shrink-0 text-neutral-400" />
              {article.author_name}
            </span>
            {dateStr && <span>· {dateStr}</span>}
          </div>
          <span className="inline-flex shrink-0 items-center gap-1">
            <Clock className="h-3 w-3" />
            {article.read_time_minutes} min
          </span>
        </div>
      </div>
    </article>
  );
}
