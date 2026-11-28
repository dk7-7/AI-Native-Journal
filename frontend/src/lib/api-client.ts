import axios from "axios";
import type {
  PublicArticleListResponse,
  PublicAskResponse,
  PublicLandingResponse,
} from "@/types/public";
import type {
  ActivityLog,
  AIGenerateResponse,
  Approval,
  Category,
  ContentItem,
  ContentListResponse,
  DashboardStats,
  RoleChange,
  User,
} from "@/types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("aicms_token");
}

export interface SseCallbacks<TMeta = Record<string, unknown>> {
  onToken: (text: string) => void;
  onMeta: (meta: TMeta) => void;
}

export async function postSseStream<TMeta = Record<string, unknown>>(
  path: string,
  body: unknown,
  callbacks: SseCallbacks<TMeta>,
  withAuth = false
): Promise<void> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    Accept: "text/event-stream",
  };
  if (withAuth) {
    const token = getStoredToken();
    if (token) headers.Authorization = `Bearer ${token}`;
  }
  const resp = await fetch(`${API_BASE_URL}${path}`, {
    method: "POST",
    headers,
    body: JSON.stringify(body),
  });
  if (!resp.ok || !resp.body) {
    const err = new Error(`SSE request failed (${resp.status})`) as Error & {
      response?: { status?: number };
    };
    err.response = { status: resp.status };
    throw err;
  }
  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n\n");
    buffer = lines.pop() ?? "";
    for (const block of lines) {
      for (const line of block.split("\n")) {
        if (!line.startsWith("data: ")) continue;
        const payload = line.slice(6).trim();
        if (!payload) continue;
        const evt = JSON.parse(payload);
        if (evt.type === "token" && typeof evt.text === "string") {
          callbacks.onToken(evt.text);
        } else if (evt.type === "meta") {
          callbacks.onMeta(evt as TMeta);
        }
      }
    }
  }
}

export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

api.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("aicms_token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

export const authApi = {
  login: async (email: string, password: string) => {
    const { data } = await api.post<{ access_token: string; user: User }>(
      "/auth/login",
      { email, password }
    );
    return data;
  },
  register: async (email: string, password: string, full_name: string) => {
    const { data } = await api.post<User>("/auth/register", {
      email,
      password,
      full_name,
    });
    return data;
  },
  me: async () => {
    const { data } = await api.get<User>("/auth/me");
    return data;
  },
};

export const dashboardApi = {
  stats: async () => {
    const { data } = await api.get<DashboardStats>("/dashboard/stats");
    return data;
  },
  activity: async (limit = 15) => {
    const { data } = await api.get<ActivityLog[]>("/dashboard/activity", {
      params: { limit },
    });
    return data;
  },
};

export const categoryApi = {
  list: async () => {
    const { data } = await api.get<Category[]>("/categories");
    return data;
  },
};

export const contentApi = {
  list: async (params?: {
    status?: string;
    category_id?: string;
    search?: string;
    page?: number;
    size?: number;
  }) => {
    const { data } = await api.get<ContentListResponse>("/content", { params });
    return data;
  },
  get: async (id: string) => {
    const { data } = await api.get<ContentItem>(`/content/${id}`);
    return data;
  },
  create: async (payload: {
    title: string;
    body_html: string;
    summary?: string;
    cover_image_alt?: string;
    cover_image_credit?: string;
    category_id?: string;
    tags?: string[];
  }) => {
    const { data } = await api.post<ContentItem>("/content", payload);
    return data;
  },
  update: async (
    id: string,
    payload: {
      title?: string;
      body_html?: string;
      summary?: string;
      cover_image_alt?: string;
      cover_image_credit?: string;
      category_id?: string;
      tags?: string[];
    }
  ) => {
    const { data } = await api.patch<ContentItem>(`/content/${id}`, payload);
    return data;
  },
  uploadCover: async (
    id: string,
    file: File,
    onProgress?: (pct: number) => void
  ) => {
    const formData = new FormData();
    formData.append("file", file);
    const { data } = await api.post<ContentItem>(`/content/${id}/cover`, formData, {
      headers: { "Content-Type": "multipart/form-data" },
      onUploadProgress: (evt) => {
        if (onProgress && evt.total) {
          onProgress(Math.round((evt.loaded / evt.total) * 100));
        }
      },
    });
    return data;
  },
  removeCover: async (id: string) => {
    const { data } = await api.delete<ContentItem>(`/content/${id}/cover`);
    return data;
  },
  remove: async (id: string) => {
    await api.delete(`/content/${id}`);
  },
  submit: async (id: string) => {
    const { data } = await api.post<ContentItem>(`/content/${id}/submit`);
    return data;
  },
  publish: async (
    id: string,
    payload?: { cover_image_alt?: string; cover_image_credit?: string }
  ) => {
    const { data } = await api.post<ContentItem>(
      `/content/${id}/publish`,
      payload
    );
    return data;
  },
  unpublish: async (id: string) => {
    const { data } = await api.post<ContentItem>(`/content/${id}/unpublish`);
    return data;
  },
};

export const aiApi = {
  generateDraft: async (payload: {
    topic: string;
    tone?: string;
    word_count?: number;
    category_id?: string;
    save_as_draft?: boolean;
  }) => {
    const { data } = await api.post<AIGenerateResponse>("/ai/generate", payload, {
      timeout: 60000,
    });
    return data;
  },
  suggestAlt: async (file: File | null, title?: string) => {
    const formData = new FormData();
    if (file) formData.append("file", file);
    if (title) formData.append("title", title);
    const { data } = await api.post<{ alt_text: string }>("/ai/suggest-alt", formData, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 25000,
    });
    return data;
  },
  coverIdea: async (title: string, summary?: string) => {
    const { data } = await api.post<{ idea: string }>("/ai/cover-idea", {
      title,
      summary,
    });
    return data;
  },
};

export const approvalApi = {
  list: async (status?: string) => {
    const { data } = await api.get<Approval[]>("/approvals", {
      params: status ? { status } : undefined,
    });
    return data;
  },
  approve: async (id: string, notes?: string) => {
    const { data } = await api.post<Approval>(`/approvals/${id}/approve`, {
      notes,
    });
    return data;
  },
  reject: async (id: string, reason: string) => {
    const { data } = await api.post<Approval>(`/approvals/${id}/reject`, {
      reason,
    });
    return data;
  },
};

export const adminApi = {
  listUsers: async () => {
    const { data } = await api.get<User[]>("/admin/users");
    return data;
  },
  createEditor: async (email: string, full_name: string, password?: string) => {
    const { data } = await api.post<User>("/admin/editors", {
      email,
      full_name,
      password,
    });
    return data;
  },
  setRole: async (userId: string, role: "user" | "editor") => {
    const { data } = await api.patch<User>(`/admin/users/${userId}/role`, {
      role,
    });
    return data;
  },
  setActive: async (userId: string, is_active: boolean) => {
    const { data } = await api.patch<User>(`/admin/users/${userId}/active`, {
      is_active,
    });
    return data;
  },
  listRoleChanges: async () => {
    const { data } = await api.get<RoleChange[]>("/admin/role-changes");
    return data;
  },
};

export const activityApi = {
  list: async (params?: {
    actor_type?: string;
    entity_type?: string;
    limit?: number;
  }) => {
    const { data } = await api.get<ActivityLog[]>("/activity", { params });
    return data;
  },
};

export const publicApi = {
  getLanding: async () => {
    const { data } = await api.get<PublicLandingResponse>("/public/landing");
    return data;
  },
  search: async (q: string, page = 1, size = 12) => {
    const { data } = await api.get<PublicArticleListResponse>("/public/search", {
      params: { q, page, size },
    });
    return data;
  },
  askLibrary: async (question: string) => {
    const { data } = await api.post<PublicAskResponse>("/public/ask", { question });
    return data;
  },
  askArticle: async (slug: string, question: string) => {
    const { data } = await api.post<PublicAskResponse>(
      `/public/articles/${encodeURIComponent(slug)}/ask`,
      { question }
    );
    return data;
  },
  chat: async (payload: {
    message: string;
    history?: { role: "user" | "assistant"; content: string }[];
    article_slug?: string;
    role?: "visitor" | "user" | "editor" | "admin";
    current_route?: string;
  }) => {
    const { data } = await api.post<PublicAskResponse>("/public/chat", payload, {
      timeout: 30000,
    });
    return data;
  },
  chatStream: async (
    payload: {
      message: string;
      history?: { role: "user" | "assistant"; content: string }[];
      article_slug?: string;
      role?: "visitor" | "user" | "editor" | "admin";
      current_route?: string;
    },
    callbacks: SseCallbacks<PublicAskResponse>
  ) => {
    await postSseStream<PublicAskResponse>("/public/chat/stream", payload, callbacks, false);
  },
  recordView: async (slug: string) => {
    const { data } = await api.post<{ slug: string; view_count: number }>(
      `/public/articles/${encodeURIComponent(slug)}/view`
    );
    return data;
  },
  translateSummary: async (slug: string, language: string) => {
    const { data } = await api.post<{
      language: string;
      bullets: string[];
      ai_generated: boolean;
    }>(`/public/articles/${encodeURIComponent(slug)}/translate-summary`, {
      language,
    });
    return data;
  },
  translateArticle: async (slug: string, language: string) => {
    const { data } = await api.post<{
      language: string;
      title: string;
      text: string;
      ai_generated: boolean;
    }>(`/public/articles/${encodeURIComponent(slug)}/translate-article`, {
      language,
    });
    return data;
  },
  listenAudio: async (slug: string, language: string) => {
    const { data } = await api.post<Blob>(
      `/public/articles/${encodeURIComponent(slug)}/listen-audio`,
      { language },
      { responseType: "blob", timeout: 60000 }
    );
    return data;
  },
};

export const knowledgeApi = {
  listDocuments: async (status?: string) => {
    const { data } = await api.get<{
      items: import("@/types").KnowledgeDocument[];
      total: number;
    }>("/knowledge/documents", {
      params: status ? { status } : undefined,
    });
    return data;
  },
  uploadDocument: async (file: File, title?: string, visibility = "private") => {
    const formData = new FormData();
    formData.append("file", file);
    if (title) formData.append("title", title);
    formData.append("visibility", visibility);
    const { data } = await api.post<import("@/types").KnowledgeDocument>(
      "/knowledge/documents",
      formData,
      { headers: { "Content-Type": "multipart/form-data" } }
    );
    return data;
  },
  reindexDocument: async (id: string) => {
    const { data } = await api.post<import("@/types").KnowledgeDocument>(
      `/knowledge/documents/${id}/reindex`
    );
    return data;
  },
  deleteDocument: async (id: string) => {
    await api.delete(`/knowledge/documents/${id}`);
  },
  ask: async (payload: {
    question: string;
    document_ids?: string[];
    history?: { role: "user" | "assistant"; content: string }[];
  }) => {
    const { data } = await api.post<import("@/types").KnowledgeAskResponse>(
      "/knowledge/ask",
      payload
    );
    return data;
  },
  askStream: async (
    payload: {
      question: string;
      document_ids?: string[];
      history?: { role: "user" | "assistant"; content: string }[];
    },
    callbacks: SseCallbacks<import("@/types").KnowledgeAskResponse>
  ) => {
    await postSseStream<import("@/types").KnowledgeAskResponse>(
      "/knowledge/ask/stream",
      payload,
      callbacks,
      true
    );
  },
  history: async () => {
    const { data } = await api.get<import("@/types").QAHistoryItem[]>(
      "/knowledge/history"
    );
    return data;
  },
  feedback: async (qaId: string, feedback: 1 | -1) => {
    const { data } = await api.post<import("@/types").QAHistoryItem>(
      `/knowledge/history/${qaId}/feedback`,
      { feedback }
    );
    return data;
  },
};

export const notificationsApi = {
  list: async (params?: {
    cursor?: string;
    limit?: number;
    unread_only?: boolean;
    type?: string;
  }) => {
    const { data } = await api.get<
      import("@/types/notification").NotificationListResponse
    >("/notifications", { params });
    return data;
  },
  unreadCount: async () => {
    const { data } = await api.get<{ unread_count: number }>(
      "/notifications/unread-count"
    );
    return data;
  },
  markRead: async (id: string) => {
    const { data } = await api.post<
      import("@/types/notification").NotificationItem
    >(`/notifications/${encodeURIComponent(id)}/read`);
    return data;
  },
  markUnread: async (id: string) => {
    const { data } = await api.post<
      import("@/types/notification").NotificationItem
    >(`/notifications/${encodeURIComponent(id)}/unread`);
    return data;
  },
  markAllRead: async () => {
    const { data } = await api.post<{ updated: number }>(
      "/notifications/read-all"
    );
    return data;
  },
  remove: async (id: string) => {
    const { data } = await api.delete<{ deleted: boolean }>(
      `/notifications/${encodeURIComponent(id)}`
    );
    return data;
  },
  clearRead: async () => {
    const { data } = await api.delete<{ deleted: number }>("/notifications");
    return data;
  },
  getPreferences: async () => {
    const { data } = await api.get<
      import("@/types/notification").NotificationPreferencesResponse
    >("/notifications/preferences");
    return data;
  },
  updatePreferences: async (
    payload: import("@/types/notification").NotificationPreferencesUpdate
  ) => {
    const { data } = await api.put<
      import("@/types/notification").NotificationPreferencesResponse
    >("/notifications/preferences", payload);
    return data;
  },
};

export const mediaApi = {
  list: async (params?: { kind?: string; category?: string; tag?: string }) => {
    const { data } = await api.get<{
      items: import("@/types").MediaAsset[];
      total: number;
    }>("/media", { params });
    return data;
  },
  search: async (params: {
    q: string;
    kind?: string;
    category?: string;
    tag?: string;
  }) => {
    const { data } = await api.get<{
      items: import("@/types").MediaAsset[];
      total: number;
    }>("/media/search", { params });
    return data;
  },
  upload: async (
    file: File,
    onProgress?: (pct: number) => void
  ): Promise<import("@/types").MediaAsset> => {
    const fd = new FormData();
    fd.append("file", file);
    const { data } = await api.post<import("@/types").MediaAsset>("/media", fd, {
      headers: { "Content-Type": "multipart/form-data" },
      onUploadProgress: (evt) => {
        if (evt.total && onProgress) {
          onProgress(Math.round((evt.loaded / evt.total) * 100));
        }
      },
    });
    return data;
  },
  get: async (id: string) => {
    const { data } = await api.get<import("@/types").MediaAsset>(`/media/${id}`);
    return data;
  },
  similar: async (id: string) => {
    const { data } = await api.get<{
      items: import("@/types").MediaAsset[];
      total: number;
    }>(`/media/${id}/similar`);
    return data;
  },
  update: async (
    id: string,
    payload: {
      ai_description?: string;
      ai_category?: string;
      ai_tags?: string[];
      ai_objects?: string[];
      visual_context?: string;
      alt_text?: string;
      ocr_text?: string;
    }
  ) => {
    const { data } = await api.patch<import("@/types").MediaAsset>(
      `/media/${id}`,
      payload
    );
    return data;
  },
  reanalyze: async (id: string) => {
    const { data } = await api.post<import("@/types").MediaAsset>(
      `/media/${id}/reanalyze`
    );
    return data;
  },
  reanalyzeFlagged: async () => {
    const { data } = await api.post<{ queued: number; media_ids: string[] }>(
      "/media/reanalyze-flagged"
    );
    return data;
  },
  useAsCover: async (id: string, contentId: string, altText?: string) => {
    const { data } = await api.post<{
      content_id: string;
      cover_image_url: string;
    }>(`/media/${id}/use-as-cover`, {
      content_id: contentId,
      alt_text: altText,
    });
    return data;
  },
  remove: async (id: string) => {
    await api.delete(`/media/${id}`);
  },
  fetchBlobUrl: async (path: string): Promise<string> => {
    const cleanPath = path.replace(/^\/api\/v1/, "");
    const { data } = await api.get<Blob>(cleanPath, { responseType: "blob" });
    return URL.createObjectURL(data);
  },
};

export const agentsApi = {
  listAgents: async () => {
    const { data } = await api.get<import("@/types").AgentDescriptor[]>(
      "/agents"
    );
    return data;
  },
  submitRun: async (task: string, agent_name?: string, media_ids?: string[]) => {
    const { data } = await api.post<import("@/types").AgentRun>("/agents/runs", {
      task,
      agent_name: agent_name || undefined,
      media_ids: media_ids && media_ids.length > 0 ? media_ids : undefined,
    });
    return data;
  },
  listRuns: async (params?: { status?: string; agent_name?: string; limit?: number; conversation_id?: string }) => {
    const { data } = await api.get<{
      items: import("@/types").AgentRun[];
      total: number;
    }>("/agents/runs", { params });
    return data;
  },
  latestRun: async () => {
    const { data } = await api.get<{
      items: import("@/types").AgentRun[];
      total: number;
    }>("/agents/runs", { params: { limit: 1 } });
    return data.items[0] ?? null;
  },
  getRun: async (id: string) => {
    const { data } = await api.get<import("@/types").AgentRun>(
      `/agents/runs/${id}`
    );
    return data;
  },
  cancelRun: async (id: string) => {
    const { data } = await api.post<import("@/types").AgentRun>(
      `/agents/runs/${id}/cancel`
    );
    return data;
  },
  retryRun: async (id: string, media_ids?: string[]) => {
    const { data } = await api.post<import("@/types").AgentRun>(
      `/agents/runs/${id}/retry`,
      media_ids && media_ids.length > 0 ? { media_ids } : undefined
    );
    return data;
  },
  confirmAction: async (actionId: string) => {
    const { data } = await api.post<import("@/types").AgentPendingAction>(
      `/agents/actions/${actionId}/confirm`
    );
    return data;
  },
  cancelAction: async (actionId: string) => {
    const { data } = await api.post<import("@/types").AgentPendingAction>(
      `/agents/actions/${actionId}/cancel`
    );
    return data;
  },
  activityStatus: async () => {
    const { data } = await api.get<import("@/types").AIActivityStatus>(
      "/agents/activity-status"
    );
    return data;
  },
  monitoring: async () => {
    const { data } = await api.get<{
      total_agent_runs: number;
      total_qa_queries: number;
      blocked_runs_count?: number;
      error_rates_by_agent: Record<string, number>;
      failed_runs: Array<{
        id: string;
        agent_name: string;
        task: string;
        error: string;
        trace_id: string;
        created_at: string;
      }>;
      latency_p50_ms: number;
      latency_p95_ms: number;
    }>("/agents/monitoring");
    return data;
  },
  budget: async () => {
    const { data } = await api.get<{
      used_tokens: number;
      daily_limit: number;
      remaining_tokens: number;
      resets_at: string;
    }>("/agents/budget");
    return data;
  },
  usage: async (days = 30) => {
    const { data } = await api.get<{
      total_calls: number;
      total_tokens: number;
      total_cached_tokens: number;
      total_cost_usd: number;
      monthly_budget_usd: number;
      retry_count: number;
      fallback_count: number;
      by_feature: Record<
        string,
        {
          calls: number;
          tokens: number;
          cost_usd: number;
        }
      >;
      by_model: Record<
        string,
        {
          calls: number;
          tokens: number;
          cost_usd: number;
        }
      >;
      by_day: Record<
        string,
        {
          calls: number;
          tokens: number;
          cost_usd: number;
        }
      >;
      top_users: Array<{
        user_id: string;
        tokens: number;
        cost_usd: number;
      }>;
      most_expensive_requests: Array<{
        id: string;
        feature: string;
        model: string;
        tokens: number;
        cost_usd: number;
        created_at: string;
      }>;
    }>("/agents/usage", { params: { days } });
    return data;
  },
};

export const adminAgentsApi = {
  listRuns: async (params?: {
    user_id?: string;
    status?: string;
    agent?: string;
    page?: number;
    size?: number;
  }) => {
    const { data } = await api.get<{
      items: import("@/types").AdminAgentRunItem[];
      total: number;
      page: number;
      size: number;
    }>("/admin/agents/runs", { params });
    return data;
  },
  getRun: async (id: string) => {
    const { data } = await api.get<import("@/types").AdminAgentRunDetail>(
      `/admin/agents/runs/${id}`
    );
    return data;
  },
  monitoring: async () => {
    const { data } = await api.get<{
      total_agent_runs: number;
      total_qa_queries: number;
      blocked_runs_count?: number;
      error_rates_by_agent: Record<string, number>;
      failed_runs: Array<{
        id: string;
        agent_name: string;
        task: string;
        error: string;
        trace_id: string;
        created_at: string;
      }>;
      latency_p50_ms: number;
      latency_p95_ms: number;
    }>("/admin/agents/monitoring");
    return data;
  },
  usage: async () => {
    const { data } = await api.get<{
      total_calls: number;
      total_tokens: number;
      total_cached_tokens: number;
      total_cost_usd: number;
      monthly_budget_usd: number;
      retry_count: number;
      fallback_count: number;
      by_feature: Record<string, { calls: number; tokens: number; cost_usd: number }>;
      by_model: Record<string, { calls: number; tokens: number; cost_usd: number }>;
      by_day: Record<string, { calls: number; tokens: number; cost_usd: number }>;
      top_users: Array<{ user_id: string; tokens: number; cost_usd: number }>;
      most_expensive_requests: Array<{
        id: string;
        feature: string;
        model: string;
        tokens: number;
        cost_usd: number;
        created_at: string;
      }>;
    }>("/admin/agents/usage");
    return data;
  },
};

export const adminAssistantApi = {
  chat: async (message: string, conversationId?: string) => {
    const { data } = await api.post<import("@/types").AgentRun>("/admin/assistant/chat", {
      message,
      conversation_id: conversationId ?? null,
    });
    return data;
  },
  history: async (limit = 50) => {
    const { data } = await api.get<{
      items: import("@/types").AgentRun[];
      total: number;
    }>("/admin/assistant/history", { params: { limit } });
    return data;
  },
  confirmAction: async (actionId: string) => {
    const { data } = await api.post<import("@/types").AgentPendingAction>(
      `/admin/assistant/actions/${actionId}/confirm`
    );
    return data;
  },
  cancelAction: async (actionId: string) => {
    const { data } = await api.post<import("@/types").AgentPendingAction>(
      `/admin/assistant/actions/${actionId}/cancel`
    );
    return data;
  },
};
