"use client";

import React from "react";
import { usePathname } from "next/navigation";
import { AnimatedGridPattern } from "@/components/ui/animated-grid-pattern";

/** Keeps AnimatedGridPattern on all public routes except `/`, which uses Hero3DBackground. */
export function PublicGridBackdrop() {
  const pathname = usePathname();
  if (pathname === "/") {
    return null;
  }
  return <AnimatedGridPattern numSquares={24} maxOpacity={0.12} />;
}
