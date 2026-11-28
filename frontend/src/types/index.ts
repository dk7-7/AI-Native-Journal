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
    suggested_category?: string;
    category_confidence?: number;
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
  index_status: "pending" | "indexing" | "indexing_embeddings" | "indexed" | "failed";
  index_stage?: string | null;
  index_progress?: number;
  chunks_done?: number;
  chunks_total?: number;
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

export interface MediaAsset {
  id: string;
  owner_id: string;
  kind: "image" | "document";
  filename: string;
  mime_type: string;
  file_size: number;
  width?: number | null;
  height?: number | null;
  exif?: Record<string, unknown> | null;
  dominant_colors?: string[] | null;
  ai_description?: string | null;
  ai_category?: string | null;
  ai_tags?: string[] | null;
  ai_objects?: string[] | null;
  visual_context?: string | null;
  alt_text?: string | null;
  ocr_text?: string | null;
  analysis_status: "pending" | "analyzing" | "done" | "failed";
  analysis_error?: string | null;
  thumbnail_url?: string | null;
  file_url?: string | null;
  score?: number | null;
  created_at: string;
}

export interface AgentDescriptor {
  name: string;
  display_name: string;
  description: string;
  capabilities: string[];
  allowed_tools: string[];
  allowed_roles: string[];
  status: string;
}

export interface AgentRunStep {
  step: string;
  detail: string;
  status: string;
  timestamp: string;
  tool?: string;
  output?: unknown;
}

export interface AgentUserRow {
  id: string;
  full_name: string;
  email: string;
  role: "admin" | "editor" | "user";
  is_active: boolean;
  created_at?: string | null;
  article_count: number;
}

export interface AgentApprovalRow {
  approval_id?: string;
  content_id: string;
  title: string;
  author_id?: string;
  author_name: string;
  author_email?: string;
  submitted_at?: string | null;
  has_cover_thumbnail?: boolean;
}

export type AgentResultBlock =
  | { type: "user_table"; rows: AgentUserRow[]; total?: number }
  | { type: "approval_list"; rows: AgentApprovalRow[]; total?: number }
  | { type: "confirmation"; action_id: string; summary: string }
  | { type: "suggestions"; items: string[] }
  | { type: "admin_redirect"; task: string; label?: string }
  | { type: "text"; text: string };

export interface AgentPendingAction {
  id: string;
  run_id: string;
  user_id: string;
  action: "submit" | "publish" | "approve" | "reject" | "change_role" | "set_active";
  content_id?: string | null;
  content_title: string;
  publish_when_approved: boolean;
  status: "awaiting_confirmation" | "confirmed" | "cancelled" | "expired" | "blocked";
  reason?: string | null;
  payload_json?: Record<string, unknown> | null;
  created_at: string;
  expires_at: string;
  confirmed_at?: string | null;
}

export interface PlanStep {
  step_id: string;
  action: string;
  agent: string;
  inputs?: Record<string, unknown>;
  depends_on?: string[];
  status: "pending" | "running" | "done" | "failed" | "skipped" | "blocked" | "awaiting_confirmation";
  detail?: string | null;
  error?: string | null;
  output?: Record<string, unknown> | null;
  verification?: Record<string, unknown> | null;
}

export interface AgentRun {
  id: string;
  user_id: string;
  conversation_id?: string | null;
  agent_name: string;
  task: string;
  status:
    | "queued"
    | "running"
    | "awaiting_confirmation"
    | "succeeded"
    | "partial"
    | "blocked"
    | "redirected"
    | "failed"
    | "cancelled";
  plan?: PlanStep[] | null;
  steps: AgentRunStep[];
  result?: Record<string, unknown> | null;
  error?: string | null;
  trace_id: string;
  started_at?: string | null;
  finished_at?: string | null;
  duration_ms?: number | null;
  model_used?: string | null;
  token_usage?: Record<string, unknown> | null;
  pending_action?: AgentPendingAction | null;
  created_at: string;
}

export interface AdminAgentRunItem {
  id: string;
  user_id: string;
  user_name: string;
  user_email: string;
  agent_name: string;
  task: string;
  status: string;
  duration_ms?: number | null;
  created_at: string;
}

export interface AdminAgentRunDetail {
  id: string;
  user_id: string;
  user_name: string;
  user_email: string;
  agent_name: string;
  task: string;
  status: string;
  plan?: PlanStep[] | null;
  steps: AgentRunStep[];
  error?: string | null;
  result_summary?: string | null;
  duration_ms?: number | null;
  created_at: string;
}

export interface AIActivityStatus {
  recent_runs: AgentRun[];
  total_runs: number;
  succeeded_runs: number;
  success_rate: number;
  active_indexing_jobs: number;
  active_media_jobs: number;
}
