"use client";

import React from "react";
import { useRouter } from "next/navigation";
import { ChevronRight, Lightbulb } from "lucide-react";
import type { AnswerKind, StructuredStep } from "@/types/public";

export interface StructuredAnswerData {
  kind?: AnswerKind;
  headline?: string;
  flow?: string[];
  steps?: StructuredStep[];
  points?: string[];
  body?: string;
  tip?: string | null;
}

interface StructuredAnswerProps {
  data: StructuredAnswerData;
}

export function StructuredAnswer({ data }: StructuredAnswerProps) {
  const router = useRouter();
  const {
    headline,
    flow = [],
    steps = [],
    points = [],
    body = "",
    tip = null,
  } = data;

  return (
    <div className="space-y-2.5 text-[13.5px] leading-[1.5] text-neutral-900 animate-in fade-in duration-150">
      {headline && (
        <p className="text-[14px] font-semibold leading-[1.45] text-neutral-900">
          {headline}
        </p>
      )}

      {flow.length > 0 && (
        <div
          aria-label="Workflow stages"
          className="flex flex-wrap items-center gap-1 pt-0.5"
        >
          {flow.map((stage, idx) => (
            <React.Fragment key={`${stage}-${idx}`}>
              <span className="inline-flex items-center rounded-full border border-brand-200 bg-brand-50 px-2 py-0.5 text-[11px] font-medium text-brand-700">
                {stage}
              </span>
              {idx < flow.length - 1 && (
                <ChevronRight
                  aria-hidden="true"
                  className="h-3 w-3 shrink-0 text-brand-400"
                />
              )}
            </React.Fragment>
          ))}
        </div>
      )}

      {steps.length > 0 && (
        <ol className="space-y-2 pt-0.5">
          {steps.map((step, idx) => (
            <li key={`${step.title}-${idx}`} className="flex items-start gap-2">
              <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-brand-600 text-[11px] font-semibold text-white">
                {idx + 1}
              </span>
              <div className="min-w-0 flex-1">
                {step.href ? (
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      router.push(step.href!);
                    }}
                    className="text-left font-semibold text-brand-700 underline decoration-brand-300 underline-offset-2 transition hover:text-brand-800"
                  >
                    {step.title}
                  </button>
                ) : (
                  <div className="font-semibold text-neutral-900">
                    {step.title}
                  </div>
                )}
                {step.detail && (
                  <p className="text-[12.5px] leading-[1.45] text-neutral-700">
                    {step.detail}
                  </p>
                )}
              </div>
            </li>
          ))}
        </ol>
      )}

      {points.length > 0 && (
        <ul className="list-disc space-y-1 pl-4 text-[13px] text-neutral-800">
          {points.map((pt, idx) => (
            <li key={`${pt}-${idx}`} className="leading-[1.45]">
              {pt}
            </li>
          ))}
        </ul>
      )}

      {body && (
        <p className="whitespace-pre-line text-[13px] leading-[1.5] text-neutral-800">
          {body}
        </p>
      )}

      {tip && (
        <div className="flex items-start gap-2 rounded-xl border border-brand-200 bg-brand-50/80 px-2.5 py-2 text-[12px] leading-[1.45] text-brand-800">
          <Lightbulb className="mt-0.5 h-3.5 w-3.5 shrink-0 text-brand-600" />
          <span>{tip}</span>
        </div>
      )}
    </div>
  );
}
