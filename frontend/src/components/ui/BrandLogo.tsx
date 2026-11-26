import React from "react";
import Image from "next/image";
import logoImg from "../../../public/logo.webp";

interface BrandLogoProps {
  className?: string;
  variant?: "default" | "white";
}

export function BrandLogo({
  className = "h-8 w-8",
  variant = "default",
}: BrandLogoProps) {
  if (variant === "white") {
    return (
      <svg
        viewBox="0 0 32 32"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className={className}
        aria-hidden="true"
      >
        <path
          d="M8.5 13L15.5 6L21 11.5L17.5 15L13 10.5V24.5L8.5 29V13Z"
          fill="#ffffff"
        />
        <path
          d="M23.5 19L16.5 26L11 20.5L14.5 17L19 21.5V7.5L23.5 3V19Z"
          fill="rgba(255,255,255,0.85)"
        />
      </svg>
    );
  }

  return (
    <span
      className={`relative inline-block shrink-0 overflow-hidden rounded-lg ${className}`}
    >
      <Image
        src={logoImg}
        alt="AI-Native Journal logo"
        fill
        sizes="48px"
        className="object-cover"
      />
    </span>
  );
}

