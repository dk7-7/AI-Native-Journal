"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertCircle, RefreshCw } from "lucide-react";
import { publicApi } from "@/lib/api-client";
import type { PublicLandingResponse } from "@/types/public";
import { IntroVideo } from "@/components/landing/IntroVideo";
import { HeroFeatured } from "@/components/landing/HeroFeatured";
import { AskLibraryBox } from "@/components/landing/AskLibraryBox";
import { LatestArticles } from "@/components/landing/LatestArticles";
import { CategoryTiles } from "@/components/landing/CategoryTiles";
import { PopularList } from "@/components/landing/PopularList";
import { WriteForUsSteps } from "@/components/landing/WriteForUsSteps";

const EMPTY_LANDING: PublicLandingResponse = {
  featured: null,
  latest: [],
  popular: [],
  categories: [],
  tags: [],
};

interface LandingClientProps {
  initialData?: PublicLandingResponse;
}

export function LandingClient({ initialData }: LandingClientProps) {
  const [replayIntro, setReplayIntro] = useState(false);

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["public-landing"],
    queryFn: () => publicApi.getLanding(),
    initialData,
    staleTime: 30_000,
  });

  const resolved: PublicLandingResponse = data ?? EMPTY_LANDING;

  return (
    <div className="mx-auto max-w-6xl space-y-14 px-4 py-10 sm:px-6">
      <IntroVideo
        forceOpen={replayIntro}
        onFinish={() => setReplayIntro(false)}
      />
      {isError && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700"
        >
          <span className="inline-flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            Unable to load live library data. Showing fallback preview.
          </span>
          <button
            type="button"
            onClick={() => refetch()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 bg-white px-3 py-1 font-medium text-red-700 hover:bg-red-100"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Retry
          </button>
        </div>
      )}

      <HeroFeatured
        article={resolved.featured}
        loading={isLoading && !data}
        onWatchIntro={() => setReplayIntro(true)}
      />

      <AskLibraryBox />

      <LatestArticles
        articles={resolved.latest}
        loading={isLoading && !data}
      />

      <CategoryTiles
        categories={resolved.categories}
        loading={isLoading && !data}
      />

      <PopularList
        articles={resolved.popular}
        tags={resolved.tags}
        loading={isLoading && !data}
      />

      <WriteForUsSteps />
    </div>
  );
}
