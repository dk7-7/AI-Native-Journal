"use client";

import React from "react";
import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Library, PenLine, ShieldCheck } from "lucide-react";
import { BrandLogo } from "@/components/ui/BrandLogo";
import loginHeroImg from "../../../public/auth/login-hero.webp";
import registerHeroImg from "../../../public/auth/register-hero.webp";

export type AuthVariant = "login" | "register";

interface AuthSplitLayoutProps {
  variant?: AuthVariant;
  children: React.ReactNode;
}

const TRUST_CHIPS = [
  { label: "AI Draft Assist", icon: PenLine },
  { label: "Editor-approved", icon: ShieldCheck },
  { label: "Ask the Library", icon: Library },
];

export function AuthSplitLayout({
  variant: propVariant,
  children,
}: AuthSplitLayoutProps) {
  const pathname = usePathname();
  const variant: AuthVariant =
    propVariant ?? (pathname === "/register" ? "register" : "login");

  const isRegister = variant === "register";
  const imageSrc = isRegister ? registerHeroImg : loginHeroImg;
  const imageAlt = isRegister
    ? "Warm sunlit reading table with open hardcover books and a brass desk lamp"
    : "Hands typing on a laptop at a bright sunlit wooden desk beside an open notebook and coffee mug";

  const headline = isRegister
    ? "Write for the library."
    : "Welcome back, author.";
  const subtext = isRegister
    ? "Draft with AI assist. Every article is human-reviewed before it goes live."
    : "Pick up your drafts, review submissions, and keep publishing.";

  return (
    <div className="min-h-screen bg-white lg:grid lg:grid-cols-12">
      {/* Mobile / Tablet slim banner (< lg) */}
      <div
        aria-hidden="true"
        className="relative h-[140px] w-full overflow-hidden rounded-none bg-brand-100 lg:hidden"
      >
        <Image
          src={imageSrc}
          alt={imageAlt}
          fill
          priority
          placeholder="blur"
          sizes="100vw"
          className="object-cover"
        />
        <div
          className="absolute inset-0"
          style={{
            background:
              "linear-gradient(to top, rgba(111,66,34,0.62), rgba(23,23,23,0.35))",
          }}
        />
        <div className="relative z-10 flex h-full flex-col justify-between p-5 text-white">
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-white/20 backdrop-blur-md border border-white/30">
              <BrandLogo variant="white" className="h-5 w-5" />
            </span>
            <span className="text-sm font-semibold tracking-tight">
              AI-Native Journal
            </span>
          </div>
          <p className="text-xs font-medium text-white/95">{headline}</p>
        </div>
      </div>

      {/* Desktop left photo panel (~55-58% width, 100% height, 0px radius) */}
      <div
        aria-hidden="true"
        className="hidden lg:block lg:col-span-7 lg:h-screen lg:sticky lg:top-0 p-0"
      >
        <div className="relative h-full w-full overflow-hidden rounded-none bg-brand-100">
          <Image
            src={imageSrc}
            alt={imageAlt}
            fill
            priority
            placeholder="blur"
            sizes="(min-width: 1024px) 55vw, 100vw"
            className="animate-ken-burns object-cover"
          />
          <div
            className="absolute inset-0"
            style={{
              background:
                "linear-gradient(to top, rgba(111,66,34,0.62), rgba(23,23,23,0.35))",
            }}
          />

          {/* Top-left white brand mark */}
          <div className="relative z-10 flex items-center gap-3 p-8 text-white">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-white/30 bg-white/20 backdrop-blur-md">
              <BrandLogo variant="white" className="h-5 w-5" />
            </span>
            <span className="text-base font-semibold tracking-tight">
              AI-Native Journal
            </span>
          </div>

          {/* Bottom-left glassmorphism card */}
          <div className="absolute inset-x-8 bottom-8 z-10 max-w-lg rounded-2xl border border-white/30 bg-white/15 p-6 text-white backdrop-blur-md shadow-lg">
            <h2 className="text-2xl font-semibold tracking-tight">
              {headline}
            </h2>
            <p className="mt-1.5 text-sm leading-relaxed text-white/90">
              {subtext}
            </p>

            <div className="mt-4 flex flex-wrap gap-2">
              {TRUST_CHIPS.map((chip) => {
                const Icon = chip.icon;
                return (
                  <span
                    key={chip.label}
                    className="inline-flex items-center gap-1.5 rounded-full border border-white/30 bg-white/15 px-3 py-1 text-xs font-medium text-white"
                  >
                    <Icon className="h-3.5 w-3.5" />
                    {chip.label}
                  </span>
                );
              })}
            </div>
          </div>
        </div>
      </div>

      {/* Right form panel (~42-45% width) */}
      <div className="relative flex flex-1 items-center justify-center px-4 py-10 sm:px-8 lg:col-span-5">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute right-0 top-0 h-72 w-72 bg-[radial-gradient(circle_at_top_right,rgba(111,66,34,0.10),transparent_65%)]"
        />
        <div className="relative z-10 w-full max-w-md space-y-4">
          <div className="flex justify-end">
            <Link
              href="/"
              className="text-xs font-medium text-neutral-500 transition hover:text-brand-600"
            >
              ← Back to journal
            </Link>
          </div>
          {children}
        </div>
      </div>
    </div>
  );
}
