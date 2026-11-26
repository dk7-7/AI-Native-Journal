import React from "react";
import Link from "next/link";
import { PenLine, ShieldCheck, Globe, ArrowRight } from "lucide-react";

const STEPS = [
  {
    number: "01",
    title: "Write with AI help",
    description:
      "Draft structured articles in our minimalist editor with Gemini AI assistance for outlines, summaries, and tags.",
    icon: PenLine,
  },
  {
    number: "02",
    title: "Submit for review",
    description:
      "Send your finished draft to the editorial queue. Human editors verify accuracy, clarity, and quality.",
    icon: ShieldCheck,
  },
  {
    number: "03",
    title: "Publish after approval",
    description:
      "Once an editor approves your version, publish it directly to the public library with full semantic indexing.",
    icon: Globe,
  },
];

export function WriteForUsSteps() {
  return (
    <section
      id="how-it-works"
      className="rounded-2xl border border-neutral-200 bg-neutral-50/60 p-6 sm:p-10"
    >
      <div className="flex flex-col justify-between gap-6 border-b border-neutral-200 pb-8 md:flex-row md:items-end">
        <div className="max-w-xl">
          <span className="inline-flex items-center rounded-full border border-brand-200 bg-brand-50 px-3 py-1 text-xs font-medium text-brand-700">
            Write for us
          </span>
          <h2 className="mt-3 text-2xl font-semibold tracking-tight text-neutral-900">
            How publishing works
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-neutral-600">
            Every contributor writes with AI-assisted tooling, and every published
            article passes human editorial review.
          </p>
        </div>

        <Link
          href="/register"
          className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-brand-600 px-5 py-2.5 text-sm font-medium text-white shadow-xs transition-colors hover:bg-brand-700"
        >
          Create an account
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>

      <div className="mt-8 grid gap-6 md:grid-cols-3">
        {STEPS.map((step) => {
          const Icon = step.icon;
          return (
            <div
              key={step.number}
              className="rounded-2xl border border-neutral-200 bg-white p-5"
            >
              <div className="flex items-center justify-between">
                <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-50 text-brand-600 border border-brand-200">
                  <Icon className="h-4 w-4" />
                </span>
                <span className="text-xs font-semibold tracking-wider text-neutral-400">
                  {step.number}
                </span>
              </div>
              <h3 className="mt-4 text-base font-semibold text-neutral-900">
                {step.title}
              </h3>
              <p className="mt-1.5 text-sm leading-relaxed text-neutral-600">
                {step.description}
              </p>
            </div>
          );
        })}
      </div>
    </section>
  );
}
