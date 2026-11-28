export interface PublicCategory {
  id: string;
  name: string;
  slug: string;
  description?: string | null;
  article_count: number;
}

export interface PublicTag {
  tag: string;
  article_count: number;
}

export interface PublicArticleCard {
  id: string;
  title: string;
  subtitle?: string | null;
  slug: string;
  summary?: string | null;
  cover_image_url?: string | null;
  cover_image_alt?: string | null;
  cover_image_width?: number | null;
  cover_image_height?: number | null;
  cover_image_blur?: string | null;
  cover_image_credit?: string | null;
  cover_image_srcset?: Record<string, string>;
  category_name?: string | null;
  category_slug?: string | null;
  author_name: string;
  read_time_minutes: number;
  view_count: number;
  published_at?: string | null;
  tags: string[];
}

export interface PublicArticleDetail extends PublicArticleCard {
  body_html: string;
  cover_image_caption?: string | null;
  ai_summary_bullets: string[];
  related_articles: PublicArticleCard[];
  prev_article?: PublicArticleCard | null;
  next_article?: PublicArticleCard | null;
}

export interface PublicArticleListResponse {
  items: PublicArticleCard[];
  total: number;
  page: number;
  size: number;
}

export interface PublicLandingResponse {
  featured?: PublicArticleCard | null;
  latest: PublicArticleCard[];
  popular: PublicArticleCard[];
  categories: PublicCategory[];
  tags: PublicTag[];
}

export interface PublicChatAction {
  label: string;
  href: string;
}

export interface StructuredStep {
  title: string;
  detail: string;
  href?: string | null;
}

export type AnswerKind = "answer" | "workflow" | "list" | "summary" | "refusal";

export interface PublicAskResponse {
  answer: string;
  sufficient_context: boolean;
  ai_generated: boolean;
  intent?: string;
  kind?: AnswerKind;
  headline?: string;
  flow?: string[];
  steps?: StructuredStep[];
  points?: string[];
  body?: string;
  tip?: string | null;
  sources: { title: string; slug: string; excerpt: string }[];
  actions?: PublicChatAction[];
  suggestions?: string[];
  article_title?: string | null;
  trace_id?: string | null;
  error_code?: string | null;
}
