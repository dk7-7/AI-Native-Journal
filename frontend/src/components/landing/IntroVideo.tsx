"use client";

import React, { useEffect, useState } from "react";

const INTRO_STORAGE_KEY = "ainative_intro_seen";
const VIDEO_SRC = "/covers/Video%20Project%206.mp4";

interface IntroVideoProps {
  forceOpen?: boolean;
  onFinish?: () => void;
}

export function IntroVideo({ forceOpen = false, onFinish }: IntroVideoProps) {
  const [visible, setVisible] = useState(false);
  const [fading, setFading] = useState(false);

  useEffect(() => {
    const reducedMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)"
    ).matches;

    if (forceOpen) {
      setFading(false);
      setVisible(true);
      return;
    }

    if (reducedMotion) return;

    const alreadySeen = sessionStorage.getItem(INTRO_STORAGE_KEY);
    if (!alreadySeen) {
      setVisible(true);
    }
  }, [forceOpen]);

  const dismiss = React.useCallback(() => {
    sessionStorage.setItem(INTRO_STORAGE_KEY, "1");
    setFading(true);
    setTimeout(() => {
      setVisible(false);
      setFading(false);
      onFinish?.();
    }, 350);
  }, [onFinish]);

  if (!visible) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="AI-Native Journal Intro Video"
      className={`fixed inset-0 z-50 h-screen w-screen overflow-hidden bg-black transition-opacity duration-300 ${
        fading ? "opacity-0" : "opacity-100"
      }`}
    >
      <video
        src={VIDEO_SRC}
        autoPlay
        muted
        playsInline
        onEnded={dismiss}
        onError={dismiss}
        className="h-full w-full object-cover"
      />
    </div>
  );
}
