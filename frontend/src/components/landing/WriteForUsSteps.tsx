import React from "react";
import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  Globe,
  PenLine,
  Send,
  ShieldCheck,
} from "lucide-react";

const LIFECYCLE_STEPS = [
  {
    title: "Draft",
    subtitle: "TipTap + Gemini AI Draft Assist",
    description:
      "Compose in a clean TipTap workspace with Gemini AI Draft Assist for outlines, summaries, and tags.",
    icon: PenLine,
  },
  {
    title: "Submit for review",
    subtitle: "Lock version for audit",
    description:
      "Send your finished draft to the editorial queue. Every submission is versioned before review.",
    icon: Send,
  },
  {
    title: "Editor approval",
    subtitle: "Independent human gate",
    description:
      "Human editors review every article for accuracy and clarity. Authors never self-approve.",
    icon: ShieldCheck,
  },
  {
    title: "Publish",
    subtitle: "Live & indexed",
    description:
      "Once approved, publish your article to the public library with automatic semantic search indexing.",
    icon: Globe,
  },
];

export function WriteForUsSteps() {
  return (
    <section
      id="how-it-works"
      aria-labelledby="write-for-us-heading"
      className="animate-reveal rounded-2xl border border-neutral-200 bg-neutral-50/70 p-6 shadow-xs sm:p-10"
    >
      <div className="flex flex-col justify-between gap-6 border-b border-neutral-200 pb-8 md:flex-row md:items-end">
        <div className="max-w-2xl">
          <div className="inline-flex items-center gap-1.5 rounded-full border border-brand-200 bg-brand-50 px-3 py-1 text-xs font-medium text-brand-700">
            <CheckCircle2 className="h-3.5 w-3.5 text-brand-600" />
            Human-governed publishing
          </div>
          <h2
            id="write-for-us-heading"
            className="mt-3 text-2xl font-semibold tracking-tight text-neutral-900"
          >
            From AI-assisted draft to editor-approved publication
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-neutral-600">
            AI accelerates drafting, while human editors approve every article
            with strict no-self-approval governance.
          </p>
        </div>

        <Link
          href="/register"
          className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-brand-600 px-5 py-2.5 text-sm font-medium text-white shadow-xs transition hover:bg-brand-700"
        >
          Create your account
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>

      <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {LIFECYCLE_STEPS.map((step, idx) => {
          const Icon = step.icon;
          return (
            <div
              key={step.title}
              className="relative flex flex-col rounded-xl border border-neutral-200 bg-white p-5 shadow-xs"
            >
              <div className="flex items-center justify-between">
                <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-brand-200 bg-brand-50 text-brand-600">
                  <Icon className="h-4 w-4" />
                </span>
                <span className="text-xs font-semibold text-neutral-400">
                  Step {idx + 1}
                </span>
              </div>

              <h3 className="mt-4 text-base font-semibold text-neutral-900">
                {step.title}
              </h3>
              <p className="mt-0.5 text-xs font-medium text-brand-600">
                {step.subtitle}
              </p>
              <p className="mt-2 text-xs leading-relaxed text-neutral-600">
                {step.description}
              </p>
            </div>
          );
        })}
      </div>
    </section>
  );
}
