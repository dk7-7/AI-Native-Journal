"use client";

import React, { useEffect, useRef, useState } from "react";
import { SendHorizontal } from "lucide-react";

const MAX_CHARS = 500;
const COUNTER_THRESHOLD = 400;

interface ChatInputProps {
  isLoading: boolean;
  isOffline: boolean;
  onSend: (text: string) => void;
  focusTrigger?: number;
}

export function ChatInput({
  isLoading,
  isOffline,
  onSend,
  focusTrigger = 0,
}: ChatInputProps) {
  const [input, setInput] = useState("");
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    inputRef.current?.focus();
  }, [focusTrigger]);

  const handleInputChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    const val = e.target.value.slice(0, MAX_CHARS);
    setInput(val);
    if (
      inputRef.current &&
      typeof CSS !== "undefined" &&
      !CSS.supports("field-sizing", "content")
    ) {
      inputRef.current.style.height = "auto";
      inputRef.current.style.height = `${Math.min(inputRef.current.scrollHeight, 96)}px`;
    }
  };

  const handleSubmit = () => {
    const trimmed = input.trim();
    if (!trimmed || isLoading || isOffline) return;
    onSend(trimmed);
    setInput("");
    if (inputRef.current) {
      if (typeof CSS !== "undefined" && !CSS.supports("field-sizing", "content")) {
        inputRef.current.style.height = "auto";
      }
      inputRef.current.focus();
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.nativeEvent.isComposing || e.keyCode === 229) return;
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const isDisabled = !input.trim() || isLoading || isOffline;

  return (
    <div className="shrink-0 border-t border-neutral-200 bg-white px-3 pt-2.5 pb-2.5">
      <div className="relative flex items-end gap-2 rounded-[1.25rem] border border-neutral-200 bg-neutral-50 px-3 py-2 transition-shadow focus-within:border-brand-600 focus-within:bg-white focus-within:shadow-[0_0_0_3px_rgba(111,66,34,0.15)]">
        <div className="min-w-0 flex-1">
          <textarea
            ref={inputRef}
            rows={1}
            value={input}
            onChange={handleInputChange}
            onKeyDown={handleKeyDown}
            placeholder="Ask a question..."
            aria-label="Ask the library assistant"
            className="chat-textarea chat-input-textarea max-h-24 w-full resize-none border-0 bg-transparent text-[14px] leading-[1.45] text-neutral-900 shadow-none outline-none ring-0 placeholder:text-neutral-400 focus:outline-none focus:ring-0 focus-visible:outline-none"
          />
          {input.length >= COUNTER_THRESHOLD && (
            <div className="mt-0.5 text-right text-[10px] leading-none text-neutral-400">
              <span className={input.length >= MAX_CHARS ? "font-medium text-red-600" : ""}>
                {input.length}/{MAX_CHARS}
              </span>
            </div>
          )}
        </div>

        <button
          type="button"
          onClick={handleSubmit}
          disabled={isDisabled}
          aria-label="Send message"
          className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-600 text-white transition hover:scale-105 hover:bg-brand-700 active:scale-95 disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:scale-100"
        >
          <SendHorizontal className="h-4 w-4" />
        </button>
      </div>

      <p className="mt-1.5 px-1 text-[10px] text-neutral-400">
        AI answers come from published articles. Verify important details.
      </p>
    </div>
  );
}
