"use client";

import React from "react";
import Image from "next/image";
import { BrandLogo } from "@/components/ui/BrandLogo";
import { resolveCoverUrl } from "@/lib/cover-url";

export { resolveCoverUrl };

const ASPECT_CLASSES = {
  "16/9": "aspect-video",
  "21/9": "aspect-[21/9]",
  "4/3": "aspect-[4/3]",
  square: "aspect-square",
} as const;

function getCategoryPlaceholderTone(categorySlug?: string | null): string {
  switch (categorySlug) {
    case "ai":
      return "from-brand-100 via-brand-50 to-brand-200/70";
    case "design":
      return "from-brand-50 via-brand-100/80 to-brand-200/60";
    case "architecture":
      return "from-brand-200/50 via-brand-100 to-brand-50";
    default:
      return "from-brand-50 to-brand-100";
  }
}

interface CoverImageProps {
  src?: string | null;
  alt: string;
  blurDataURL?: string | null;
  aspect?: keyof typeof ASPECT_CLASSES;
  sizes?: string;
  priority?: boolean;
  hoverZoom?: boolean;
  categorySlug?: string | null;
  className?: string;
  compactFallback?: boolean;
}

export function CoverImage({
  src,
  alt,
  blurDataURL,
  aspect = "16/9",
  sizes = "(min-width: 1024px) 33vw, 100vw",
  priority = false,
  hoverZoom = false,
  categorySlug,
  className = "",
  compactFallback = false,
}: CoverImageProps) {
  const resolved = resolveCoverUrl(src);
  const aspectClass = ASPECT_CLASSES[aspect];

  return (
    <div
      className={`relative w-full overflow-hidden bg-brand-50 ${aspectClass} ${className}`}
    >
      {resolved ? (
        <Image
          src={resolved}
          alt={alt}
          fill
          sizes={sizes}
          priority={priority}
          placeholder={blurDataURL ? "blur" : "empty"}
          blurDataURL={blurDataURL || undefined}
          className={`object-cover ${
            hoverZoom
              ? "transition-transform duration-500 motion-safe:group-hover:scale-[1.03]"
              : ""
          }`}
        />
      ) : (
        <div
          aria-hidden={alt === ""}
          className={`flex h-full w-full items-center justify-center bg-gradient-to-br ${getCategoryPlaceholderTone(
            categorySlug
          )}`}
        >
          <BrandLogo
            className={`${
              compactFallback ? "h-5 w-5" : "h-10 w-10"
            } opacity-20`}
          />
        </div>
      )}
    </div>
  );
}
