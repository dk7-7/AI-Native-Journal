"use client";

import React from "react";

interface RagAnswerViewProps {
  answer: string;
  errorCode?: string | null;
  className?: string;
}

const ERROR_MESSAGES: Record<string, string> = {
  model_timeout: "The AI model timed out; showing the best grounded excerpt.",
  invalid_output: "The AI response could not be validated; showing a grounded excerpt.",
  rate_limited: "Rate limit reached; please wait a moment before retrying.",
};

export function RagAnswerView({ answer, errorCode, className }: RagAnswerViewProps) {
  return (
    <div className={className}>
      {errorCode && ERROR_MESSAGES[errorCode] && (
        <p className="text-[11px] opacity-75 mb-1">{ERROR_MESSAGES[errorCode]}</p>
      )}
      <div className="whitespace-pre-wrap leading-relaxed">{answer}</div>
    </div>
  );
}
