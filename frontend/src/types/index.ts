export type UserRole = "admin" | "editor" | "user";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
  capabilities?: Record<string, boolean>;
}

export interface RoleChange {
  id: string;
  target_user_id: string;
  old_role: string;
  new_role: string;
  changed_by: string;
  created_at: string;
}

export type ContentStatus =
  | "draft"
  | "pending_review"
  | "approved"
  | "published"
  | "rejected"
  | "archived";

export interface Category {
  id: string;
  name: string;
  slug: string;
  description?: string | null;
}

export interface ContentItem {
  id: string;
  title: string;
  slug: string;
  body_html: string;
  summary?: string | null;
  cover_image_url?: string | null;
  cover_image_alt?: string | null;
  cover_image_width?: number | null;
  cover_image_height?: number | null;
  cover_image_blur?: string | null;
  cover_image_credit?: string | null;
  cover_image_srcset?: Record<string, string>;
  status: ContentStatus;
  category_id?: string | null;
  author_id?: string | null;
  created_by_agent: boolean;
  content_version?: number;
  rejection_reason?: string | null;
  created_at: string;
  updated_at: string;
  published_at?: string | null;
  tags: string[];
}

export interface ContentListResponse {
  items: ContentItem[];
  total: number;
  page: number;
  size: number;
}

export interface Approval {
  id: string;
  content_id: string;
  content_version?: number;
  requested_by: string;
  status: "pending" | "approved" | "rejected";
  reviewer_id?: string | null;
  reviewer_notes?: string | null;
  created_at: string;
  decided_at?: string | null;
  content_title?: string | null;
  content_status?: string | null;
}

export interface ActivityLog {
  id: string;
  actor_type: string;
  actor_id: string;
  action: string;
  entity_type?: string | null;
  entity_id?: string | null;
  details_json?: Record<string, unknown> | null;
  created_at: string;
}

export interface DashboardArticleCounts {
  drafts: number;
  pending_review: number;
  approved: number;
  published: number;
}

export interface DashboardRecentItem {
  id: string;
  title: string;
  status: string;
  content_version: number;
  updated_at: string;
  author_id: string;
  author_name?: string | null;
  cover_image_url?: string | null;
  cover_image_blur?: string | null;
  cover_image_srcset?: Record<string, string> | null;
}

export interface DashboardStats {
  scope: "own" | "all";
  stats: DashboardArticleCounts;
  recent: DashboardRecentItem[];
  review_queue_count?: number | null;
  needs_review?: DashboardRecentItem[];
  content_by_status: Record<string, number>;
  pending_approvals: number;
  total_categories: number;
  total_content: number;
}

export interface AIGenerateResponse {
  draft: {
    title: string;
    summary: string;
    body_html: string;
    tags: string[];
  };
  content_id?: string | null;
  created_by_agent: boolean;
  model_used: string;
}

export interface KnowledgeDocument {
  id: string;
  owner_id: string;
  title: string;
  filename: string;
  mime_type: string;
  file_size: number;
  source_type: string;
  visibility: string;
  page_count: number;
  chunk_count: number;
  index_status: "pending" | "indexing" | "indexed" | "failed";
  index_error?: string | null;
  embedding_model: string;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeSource {
  chunk_number: number;
  chunk_id: string;
  document_id: string;
  title: string;
  page: number;
  snippet: string;
  score: number;
}

export interface KnowledgeAskResponse {
  qa_id: string;
  answer: string;
  sufficient_context: boolean;
  sources: KnowledgeSource[];
  trace_id: string;
}

export interface QAHistoryItem {
  id: string;
  question: string;
  answer: string;
  sufficient_context: boolean;
  citations: KnowledgeSource[];
  feedback?: number | null;
  trace_id: string;
  created_at: string;
}
