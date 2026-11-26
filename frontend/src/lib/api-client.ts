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
