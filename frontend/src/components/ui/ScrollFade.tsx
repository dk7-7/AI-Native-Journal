"use client";

import React from "react";

interface ScrollFadeProps extends React.HTMLAttributes<HTMLDivElement> {
  ariaLabel: string;
  children: React.ReactNode;
  containerClassName?: string;
  scrollRef?: React.RefObject<HTMLDivElement | null>;
}

export function ScrollFade({
  ariaLabel,
  children,
  className = "",
  containerClassName = "",
  scrollRef,
  role = "region",
  ...rest
}: ScrollFadeProps) {
  return (
    <div className={`relative min-h-0 ${containerClassName}`}>
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 top-0 z-10 h-4 bg-gradient-to-b from-white to-transparent"
      />
      <div
        ref={scrollRef}
        tabIndex={0}
        role={role}
        aria-label={ariaLabel}
        className={`h-full overflow-y-auto overscroll-contain ${className}`}
        {...rest}
      >
        {children}
      </div>
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 bottom-0 z-10 h-4 bg-gradient-to-t from-white to-transparent"
      />
    </div>
  );
}
