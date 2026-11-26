import type {
  PublicArticleDetail,
  PublicArticleListResponse,
  PublicCategory,
  PublicLandingResponse,
  PublicTag,
} from "@/types/public";

const SERVER_API_BASE =
  process.env.INTERNAL_API_BASE_URL ||
  process.env.NEXT_PUBLIC_API_BASE_URL ||
  "http://127.0.0.1:8000/api/v1";

async function serverFetch<T>(path: string): Promise<T | null> {
  try {
    const res = await fetch(`${SERVER_API_BASE}${path}`, {
      next: { revalidate: 30 },
    });
    if (!res.ok) return null;
    return (await res.json()) as T;
  } catch {
    return null;
  }
}

export async function fetchPublicLanding(): Promise<PublicLandingResponse> {
  return (
    (await serverFetch<PublicLandingResponse>("/public/landing")) || {
      featured: null,
      latest: [],
      popular: [],
      categories: [],
      tags: [],
    }
  );
}

export async function fetchPublicArticles(params: Record<string, string | number | undefined>) {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== "") sp.set(k, String(v));
  });
  const qs = sp.toString();
  return (
    (await serverFetch<PublicArticleListResponse>(
      `/public/articles${qs ? `?${qs}` : ""}`
    )) || { items: [], total: 0, page: 1, size: 9 }
  );
}

export async function fetchPublicArticle(slug: string): Promise<PublicArticleDetail | null> {
  return serverFetch<PublicArticleDetail>(`/public/articles/${encodeURIComponent(slug)}`);
}

export async function fetchPublicCategories(): Promise<PublicCategory[]> {
  return (await serverFetch<PublicCategory[]>("/public/categories")) || [];
}

export async function fetchPublicTags(): Promise<PublicTag[]> {
  return (await serverFetch<PublicTag[]>("/public/tags")) || [];
}
