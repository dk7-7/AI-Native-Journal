export interface NotificationItem {
  id: string;
  user_id: string;
  type: string;
  title: string;
  body: string;
  link?: string | null;
  entity_type?: string | null;
  entity_id?: string | null;
  actor_id?: string | null;
  is_read: boolean;
  read_at?: string | null;
  created_at: string;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  next_cursor?: string | null;
  unread_count: number;
}

export interface NotificationPreferenceItem {
  category: "review" | "publishing" | "account" | "documents";
  label: string;
  description: string;
  in_app: boolean;
  email: boolean;
}

export interface NotificationPreferencesResponse {
  items: NotificationPreferenceItem[];
  email_digest: "off" | "daily" | "weekly";
  quiet_hours_start?: string | null;
  quiet_hours_end?: string | null;
}

export interface NotificationPreferencesUpdate {
  items: Array<{
    category: "review" | "publishing" | "account" | "documents";
    in_app: boolean;
    email: boolean;
  }>;
  email_digest: "off" | "daily" | "weekly";
  quiet_hours_start?: string | null;
  quiet_hours_end?: string | null;
}
