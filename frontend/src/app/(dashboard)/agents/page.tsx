"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDown,
  Bot,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  Copy,
  ExternalLink,
  ImagePlus,
  Info,
  Loader2,
  Paperclip,
  RefreshCw,
  Send,
  Sparkles,
  Square,
  X,
  XCircle,
} from "lucide-react";
import { adminAgentsApi, adminAssistantApi, agentsApi, mediaApi } from "@/lib/api-client";
import { resolveAgentsTab } from "@/lib/agents-tab-state";
import { useAuth } from "@/lib/auth";
import type {
  AgentApprovalRow,
  AgentDescriptor,
  AgentResultBlock,
  AgentRun,
  AgentUserRow,
  MediaAsset,
} from "@/types";

const TOKENS = {
  radius: {
    sm: "rounded-[8px]",
    md: "rounded-[12px]",
    lg: "rounded-[16px]",
  },
  shadow: "shadow-[0_1px_3px_rgba(45,28,16,0.06)]",
  type: {
    pageTitle: "text-[28px] leading-[1.2] font-semibold tracking-tight text-neutral-900",
    sectionTitle: "text-[18px] leading-[1.3] font-semibold text-neutral-900",
    body: "text-[15px] leading-[1.55]",
    meta: "text-[13px] leading-[1.4] text-neutral-600",
  },
} as const;

const EXAMPLE_TASKS = [
  "Write an article about renewable energy",
  "Search my documents for World War 1",
  "Submit my draft 'Title' for approval",
];

const ADMIN_EXAMPLE_TASKS = [
  "List all users with their roles",
  "Show pending approvals",
  "Who are the editors?",
  "Make [email] an editor",
];

function formatDuration(ms?: number | null): string {
  if (ms == null || ms < 0) return "";
  if (ms < 1000) return `${ms} ms`;
  const totalSec = ms / 1000;
  if (totalSec < 60) return `${totalSec.toFixed(1)} s`;
  const mins = Math.floor(totalSec / 60);
  const secs = Math.round(totalSec % 60);
  return `${mins} m ${secs} s`;
}

function formatRelativeTime(iso: string): string {
  const diffMs = Date.now() - new Date(iso).getTime();
  const sec = Math.max(0, Math.floor(diffMs / 1000));
  if (sec < 45) return "just now";
  const min = Math.floor(sec / 60);
  if (min < 60) return `${min} min ago`;
  const hr = Math.floor(min / 60);
  if (hr < 24) return `${hr} hr ago`;
  const days = Math.floor(hr / 24);
  return `${days}d ago`;
}

function friendlyAgentName(rawId: string, agents: AgentDescriptor[]): string {
  const found = agents.find((a) => a.name === rawId);
  if (found) return found.display_name;
  return rawId
    .replace(/_agent$/, "")
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

function UserTableBlock({ rows }: { rows: AgentUserRow[] }) {
  const [filter, setFilter] = useState<"all" | "editor" | "user" | "inactive">("all");
  const [sortField, setSortField] = useState<"role" | "name" | "articles">("role");
  const [sortAsc, setSortAsc] = useState(true);
  const [copiedCsv, setCopiedCsv] = useState(false);

  const filtered = useMemo(() => {
    const base = rows.filter((r) => {
      if (filter === "editor") return r.role === "editor";
      if (filter === "user") return r.role === "user";
      if (filter === "inactive") return !r.is_active;
      return true;
    });
    const order: Record<string, number> = { admin: 0, editor: 1, user: 2 };
    return [...base].sort((a, b) => {
      let cmp = 0;
      if (sortField === "role") {
        cmp = (order[a.role] ?? 9) - (order[b.role] ?? 9);
      } else if (sortField === "name") {
        cmp = (a.full_name || "").localeCompare(b.full_name || "");
      } else {
        cmp = (a.article_count ?? 0) - (b.article_count ?? 0);
      }
      return sortAsc ? cmp : -cmp;
    });
  }, [rows, filter, sortField, sortAsc]);

  const toggleSort = (field: "role" | "name" | "articles") => {
    if (sortField === field) {
      setSortAsc((v) => !v);
    } else {
      setSortField(field);
      setSortAsc(true);
    }
  };

  const handleCopyCsv = async () => {
    const esc = (v: unknown) => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const header = ["Name", "Email", "Role", "Status", "Articles"].join(",");
    const lines = filtered.map((r) =>
      [
        esc(r.full_name),
        esc(r.email),
        esc(r.role === "user" ? "Author" : r.role),
        esc(r.is_active ? "Active" : "Inactive"),
        r.article_count,
      ].join(",")
    );
    await navigator.clipboard.writeText([header, ...lines].join("\n"));
    setCopiedCsv(true);
    setTimeout(() => setCopiedCsv(false), 1800);
  };

  const admins = rows.filter((r) => r.role === "admin").length;
  const editors = rows.filter((r) => r.role === "editor").length;
  const authors = rows.filter((r) => r.role === "user").length;

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-[13px] font-medium text-neutral-700">
          {rows.length} {rows.length === 1 ? "user" : "users"}: {admins} admin, {editors}{" "}
          {editors === 1 ? "editor" : "editors"}, {authors} {authors === 1 ? "author" : "authors"}
        </p>
        <div className="flex flex-wrap items-center gap-1">
          {(
            [
              { key: "all", label: "All" },
              { key: "editor", label: "Editors" },
              { key: "user", label: "Authors" },
              { key: "inactive", label: "Inactive" },
            ] as const
          ).map((chip) => (
            <button
              key={chip.key}
              type="button"
              onClick={() => setFilter(chip.key)}
              className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium focus:outline-none focus:ring-2 focus:ring-brand-600/30 ${
                filter === chip.key
                  ? "border-brand-700 bg-brand-700 text-white"
                  : "border-neutral-300 bg-neutral-50 text-neutral-700 hover:border-brand-400"
              }`}
            >
              {chip.label}
            </button>
          ))}
          <button
            type="button"
            onClick={() => void handleCopyCsv()}
            className={`inline-flex items-center gap-1 rounded-full border border-neutral-300 bg-white px-2.5 py-0.5 text-[11px] font-medium text-neutral-700 hover:bg-neutral-50 focus:outline-none focus:ring-2 focus:ring-brand-600/30`}
          >
            {copiedCsv ? <Check className="h-3 w-3 text-emerald-700" /> : <Copy className="h-3 w-3" />}
            {copiedCsv ? "Copied CSV" : "Copy as CSV"}
          </button>
        </div>
      </div>

      <div className={`overflow-x-auto border border-neutral-200 ${TOKENS.radius.md}`}>
        <table className="w-full text-left text-[13px]">
          <thead className="border-b border-neutral-200 bg-neutral-50 text-neutral-700">
            <tr>
              <th className="px-3 py-2">
                <button
                  type="button"
                  onClick={() => toggleSort("name")}
                  className="font-semibold hover:text-neutral-900 focus:outline-none focus:underline"
                >
                  Name {sortField === "name" ? (sortAsc ? "↑" : "↓") : ""}
                </button>
              </th>
              <th className="px-3 py-2 font-semibold">Email</th>
              <th className="px-3 py-2">
                <button
                  type="button"
                  onClick={() => toggleSort("role")}
                  className="font-semibold hover:text-neutral-900 focus:outline-none focus:underline"
                >
                  Role {sortField === "role" ? (sortAsc ? "↑" : "↓") : ""}
                </button>
              </th>
              <th className="px-3 py-2 font-semibold">Status</th>
              <th className="px-3 py-2 text-right">
                <button
                  type="button"
                  onClick={() => toggleSort("articles")}
                  className="font-semibold hover:text-neutral-900 focus:outline-none focus:underline"
                >
                  Articles {sortField === "articles" ? (sortAsc ? "↑" : "↓") : ""}
                </button>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100 bg-white">
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-3 py-4 text-center text-neutral-600">
                  No users match this filter.
                </td>
              </tr>
            ) : (
              filtered.map((u) => (
                <tr key={u.id} className="hover:bg-neutral-50/70">
                  <td className="px-3 py-2 font-medium text-neutral-900">{u.full_name}</td>
                  <td className="px-3 py-2 text-neutral-700">{u.email}</td>
                  <td className="px-3 py-2">
                    <span
                      className={`inline-block rounded-full border px-2 py-0.5 text-[11px] font-medium capitalize ${
                        u.role === "admin"
                          ? "border-brand-300 bg-brand-50 text-brand-800"
                          : u.role === "editor"
                          ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                          : "border-neutral-300 bg-neutral-50 text-neutral-700"
                      }`}
                    >
                      {u.role === "user" ? "Author" : u.role}
                    </span>
                  </td>
                  <td className="px-3 py-2">
                    <span
                      className={`text-[12px] font-medium ${
                        u.is_active ? "text-emerald-800" : "text-neutral-600"
                      }`}
                    >
                      {u.is_active ? "Active" : "Inactive"}
                    </span>
                  </td>
                  <td className="px-3 py-2 text-right tabular-nums text-neutral-800">
                    {u.article_count}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function ApprovalListBlock({ rows }: { rows: AgentApprovalRow[] }) {
  if (rows.length === 0) {
    return (
      <p className="text-xs text-neutral-600">
        No articles are currently pending review.
      </p>
    );
  }
  return (
    <div className="divide-y divide-neutral-100 rounded-xl border border-neutral-200 bg-white">
      {rows.map((item) => {
        const ageLabel = item.submitted_at
          ? new Date(item.submitted_at).toLocaleDateString()
          : "Recently";
        return (
          <div
            key={item.approval_id || item.content_id}
            className="flex items-center justify-between gap-3 px-3 py-2.5 text-xs"
          >
            <div className="min-w-0">
              <p className="truncate font-medium text-neutral-900">{item.title}</p>
              <p className="text-[11px] text-neutral-500">
                by {item.author_name} · {ageLabel}
                {item.has_cover_thumbnail ? " · Cover attached" : ""}
              </p>
            </div>
            <Link
              href={`/content/${item.content_id}`}
              className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-brand-200 bg-brand-50 px-2.5 py-1 text-[11px] font-medium text-brand-700 hover:bg-brand-100"
            >
              Open
              <ExternalLink className="h-3 w-3" />
            </Link>
          </div>
        );
      })}
    </div>
  );
}

function RunStatusBadge({ status }: { status: AgentRun["status"] }) {
  if (status === "succeeded") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700">
        <CheckCircle2 className="h-3 w-3" />
        Succeeded
      </span>
    );
  }
  if (status === "awaiting_confirmation") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-brand-200 bg-brand-50 px-2.5 py-0.5 text-[11px] font-medium text-brand-700">
        <Clock className="h-3 w-3" />
        Awaiting confirmation
      </span>
    );
  }
  if (status === "running" || status === "queued") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-brand-200 bg-brand-50 px-2.5 py-0.5 text-[11px] font-medium text-brand-700">
        <Loader2 className="h-3 w-3 animate-spin" />
        {status === "running" ? "Running" : "Queued"}
      </span>
    );
  }
  if (status === "partial") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-[11px] font-medium text-amber-800">
        <Clock className="h-3 w-3" />
        Partial
      </span>
    );
  }
  if (status === "blocked") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-[11px] font-medium text-amber-800">
        Blocked
      </span>
    );
  }
  if (status === "redirected") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-brand-200 bg-brand-50 px-2.5 py-0.5 text-[11px] font-medium text-brand-800">
        Redirected
      </span>
    );
  }
  if (status === "cancelled") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-neutral-200 bg-neutral-100 px-2.5 py-0.5 text-[11px] font-medium text-neutral-600">
        Cancelled
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-red-200 bg-red-50 px-2.5 py-0.5 text-[11px] font-medium text-red-700">
      <XCircle className="h-3 w-3" />
      Failed
    </span>
  );
}

export default function AgentsPage() {
  const { user, isAdmin } = useAuth();
  const queryClient = useQueryClient();

  const [activeTab, setActiveTab] = useState<"my" | "assistant" | "history" | "oversight">("my");
  const activeTabView = isAdmin
    ? activeTab === "my" ? "assistant" : activeTab
    : activeTab === "assistant" || activeTab === "oversight" ? "my" : activeTab;
  const agentQueryScope = [user?.id ?? "anon", user?.role ?? "anon"] as const;
  const [assistantTask, setAssistantTask] = useState("");
  const [assistantError, setAssistantError] = useState<string | null>(null);
  const assistantTextareaRef = useRef<HTMLTextAreaElement>(null);
  const [oversightUserFilter, setOversightUserFilter] = useState("");
  const [oversightStatusFilter, setOversightStatusFilter] = useState("");
  const [oversightAgentFilter, setOversightAgentFilter] = useState("");
  const [oversightRunId, setOversightRunId] = useState<string | null>(null);
  const [task, setTask] = useState("");
  const [selectedAgent, setSelectedAgent] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [agentFilter, setAgentFilter] = useState("");
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [drawerRunId, setDrawerRunId] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [attachedMedia, setAttachedMedia] = useState<MediaAsset[]>([]);
  const [uploadingFiles, setUploadingFiles] = useState(false);
  const [showPolicyNote, setShowPolicyNote] = useState(false);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [expandedStepsByRun, setExpandedStepsByRun] = useState<Record<string, boolean>>({});
  const [expandedAgentInfo, setExpandedAgentInfo] = useState<string | null>(null);
  const [copiedRunId, setCopiedRunId] = useState<string | null>(null);
  const [isNearBottom, setIsNearBottom] = useState(true);
  const [hasNewBelow, setHasNewBelow] = useState(false);
  const photoInputRef = useRef<HTMLInputElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const retryCoverInputRef = useRef<HTMLInputElement>(null);
  const threadScrollRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (!user) return;
    const queryTab = new URLSearchParams(window.location.search).get("tab");
    const savedTab = window.sessionStorage.getItem("agents-active-tab");
    const requestedTab = queryTab || savedTab;
    setActiveTab(resolveAgentsTab(user.role, requestedTab));
  }, [isAdmin, user?.id]);

  useEffect(() => {
    if (user) window.sessionStorage.setItem("agents-active-tab", activeTabView);
  }, [activeTabView, user]);

  const handleAttachFiles = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    const remainingSlots = Math.max(0, 5 - attachedMedia.length);
    if (remainingSlots === 0) {
      setSubmitError("You can attach up to 5 files per task.");
      return;
    }
    setSubmitError(null);
    setUploadingFiles(true);
    try {
      const toUpload = Array.from(files).slice(0, remainingSlots);
      const uploaded: MediaAsset[] = [];
      for (const f of toUpload) {
        const asset = await mediaApi.upload(f);
        uploaded.push(asset);
      }
      setAttachedMedia((prev) => [...prev, ...uploaded]);
    } catch (err: unknown) {
      const data = (err as { response?: { data?: { message?: unknown; detail?: unknown } } })
        ?.response?.data;
      const raw = data?.message ?? data?.detail;
      setSubmitError(typeof raw === "string" ? raw : "Failed to upload attachment.");
    } finally {
      setUploadingFiles(false);
    }
  };

  const { data: agents = [] } = useQuery({
    queryKey: ["agents-registry", ...agentQueryScope],
    queryFn: () => agentsApi.listAgents(),
  });

  const { data: adminAssistantHistory } = useQuery({
    queryKey: ["admin-assistant-history", ...agentQueryScope],
    queryFn: () => adminAssistantApi.history(50),
    enabled: isAdmin && activeTabView === "assistant",
  });

  const adminChatMut = useMutation({
    mutationFn: (msg: string) => adminAssistantApi.chat(msg),
    onSuccess: () => {
      setAssistantTask("");
      setAssistantError(null);
      queryClient.invalidateQueries({
        queryKey: ["admin-assistant-history", ...agentQueryScope],
      });
    },
    onError: (err: unknown) => {
      const msg =
        (err as { response?: { data?: { message?: string; detail?: string } } })
          ?.response?.data?.message ||
        (err as { response?: { data?: { detail?: string } } })?.response?.data
          ?.detail ||
        "Could not process admin request.";
      setAssistantError(typeof msg === "string" ? msg : "Could not process admin request.");
    },
  });

  const adminConfirmMut = useMutation({
    mutationFn: (actionId: string) => adminAssistantApi.confirmAction(actionId),
    onSuccess: () => {
      setAssistantError(null);
      queryClient.invalidateQueries({
        queryKey: ["admin-assistant-history", ...agentQueryScope],
      });
    },
    onError: (err: unknown) => {
      const msg =
        (err as { response?: { data?: { message?: string; detail?: string } } })
          ?.response?.data?.message ||
        (err as { response?: { data?: { detail?: string } } })?.response?.data
          ?.detail ||
        "Could not confirm action.";
      setAssistantError(typeof msg === "string" ? msg : "Could not confirm action.");
    },
  });

  const adminCancelMut = useMutation({
    mutationFn: (actionId: string) => adminAssistantApi.cancelAction(actionId),
    onSuccess: () => {
      setAssistantError(null);
      queryClient.invalidateQueries({
        queryKey: ["admin-assistant-history", ...agentQueryScope],
      });
    },
  });

  const { data: monitoring } = useQuery({
    queryKey: ["admin-agents-monitoring", ...agentQueryScope],
    queryFn: () => adminAgentsApi.monitoring(),
    enabled: isAdmin && activeTabView === "oversight",
  });

  const { data: budget } = useQuery({
    queryKey: ["agents-budget", ...agentQueryScope],
    queryFn: () => agentsApi.budget(),
    enabled: !!user,
    refetchInterval: 30000,
  });

  const { data: usage } = useQuery({
    queryKey: ["admin-agents-usage", ...agentQueryScope],
    queryFn: () => adminAgentsApi.usage(),
    enabled: isAdmin && activeTabView === "oversight",
  });

  const { data: latestRunData } = useQuery({
    queryKey: ["agent-latest-run", ...agentQueryScope],
    queryFn: () => agentsApi.latestRun(),
    enabled: !!user,
  });

  const { data: runsData } = useQuery({
    queryKey: ["agent-runs", ...agentQueryScope, statusFilter, agentFilter],
    queryFn: () =>
      agentsApi.listRuns({
        status: statusFilter || undefined,
        agent_name: agentFilter || undefined,
      }),
    enabled: !!user,
    refetchInterval: (q) => {
      const items = q.state.data?.items ?? [];
      return items.some((r) => r.status === "queued" || r.status === "running")
        ? 1500
        : false;
    },
  });

  const { data: oversightRunsData } = useQuery({
    queryKey: [
      "admin-agents-runs",
      ...agentQueryScope,
      oversightUserFilter,
      oversightStatusFilter,
      oversightAgentFilter,
    ],
    queryFn: () =>
      adminAgentsApi.listRuns({
        user_id: oversightUserFilter || undefined,
        status: oversightStatusFilter || undefined,
        agent: oversightAgentFilter || undefined,
      }),
    enabled: isAdmin && activeTabView === "oversight",
  });

  const { data: oversightDetail } = useQuery({
    queryKey: ["admin-agents-run-detail", ...agentQueryScope, oversightRunId],
    queryFn: () => adminAgentsApi.getRun(oversightRunId!),
    enabled: isAdmin && activeTabView === "oversight" && !!oversightRunId,
  });

  const runs = useMemo(() => runsData?.items ?? [], [runsData]);
  const actionParam =
    typeof window !== "undefined"
      ? new URLSearchParams(window.location.search).get("action_id")
      : null;
  const liveRun = useMemo(
    () =>
      runs.find((r) => r.id === activeRunId) ??
      (actionParam ? runs.find((r) => r.pending_action?.id === actionParam) : undefined) ??
      runs[0] ??
      latestRunData ??
      null,
    [runs, latestRunData, activeRunId, actionParam]
  );
  const drawerRun = useMemo(
    () => runs.find((r) => r.id === drawerRunId) ?? null,
    [runs, drawerRunId]
  );

  const retryMut = useMutation({
    mutationFn: ({ id, mediaIds }: { id: string; mediaIds?: string[] }) =>
      agentsApi.retryRun(id, mediaIds),
    onSuccess: (updated) => {
      setActiveRunId(updated.id);
      queryClient.invalidateQueries({ queryKey: ["agent-runs"] });
    },
  });

  const handleRetryWithCover = async (runId: string, files: FileList | null) => {
    if (!files || files.length === 0) return;
    setUploadingFiles(true);
    setSubmitError(null);
    try {
      const asset = await mediaApi.upload(files[0]);
      retryMut.mutate({ id: runId, mediaIds: [asset.id] });
    } catch (err: unknown) {
      const data = (err as { response?: { data?: { message?: unknown; detail?: unknown } } })
        ?.response?.data;
      const raw = data?.message ?? data?.detail;
      setSubmitError(typeof raw === "string" ? raw : "Failed to upload cover image.");
    } finally {
      setUploadingFiles(false);
    }
  };

  useEffect(() => {
    if (
      liveRun &&
      (liveRun.status === "succeeded" ||
        liveRun.status === "partial" ||
        liveRun.status === "awaiting_confirmation")
    ) {
      queryClient.invalidateQueries({ queryKey: ["content"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    }
  }, [liveRun?.id, liveRun?.status, queryClient]);

  const submitMut = useMutation({
    mutationFn: ({ t, a, m }: { t: string; a?: string; m?: string[] }) =>
      agentsApi.submitRun(t, a, m),
    onSuccess: (created) => {
      setSubmitError(null);
      setActiveRunId(created.id);
      setTask("");
      setAttachedMedia([]);
      queryClient.invalidateQueries({ queryKey: ["agent-runs"] });
    },
    onError: (err: unknown) => {
      const data = (err as { response?: { data?: { message?: unknown; detail?: unknown } } })
        ?.response?.data;
      const raw = data?.message ?? data?.detail;
      let msg = "Failed to submit agent task.";
      if (typeof raw === "string") {
        msg = raw;
      } else if (Array.isArray(raw)) {
        msg = raw
          .map((e) => (typeof e === "object" && e && "msg" in e ? String((e as { msg: unknown }).msg) : String(e)))
          .join(", ");
      } else if (typeof raw === "object" && raw && "msg" in raw) {
        msg = String((raw as { msg: unknown }).msg);
      }
      setSubmitError(msg);
    },
  });

  const cancelMut = useMutation({
    mutationFn: (id: string) => agentsApi.cancelRun(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["agent-runs"] });
    },
  });

  const confirmActionMut = useMutation({
    mutationFn: (actionId: string) => agentsApi.confirmAction(actionId),
    onSuccess: () => {
      setActionError(null);
      queryClient.invalidateQueries({ queryKey: ["agent-runs"] });
      queryClient.invalidateQueries({ queryKey: ["content-list"] });
    },
    onError: (err: unknown) => {
      const msg =
        (err as { response?: { data?: { message?: string; detail?: string } } })
          ?.response?.data?.message ||
        (err as { response?: { data?: { detail?: string } } })?.response?.data
          ?.detail ||
        "Could not confirm action.";
      setActionError(typeof msg === "string" ? msg : "Could not confirm action.");
    },
  });

  const cancelActionMut = useMutation({
    mutationFn: (actionId: string) => agentsApi.cancelAction(actionId),
    onSuccess: () => {
      setActionError(null);
      queryClient.invalidateQueries({ queryKey: ["agent-runs"] });
    },
  });

  // Chronological runs with consecutive identical prompts grouped
  const groupedRuns = useMemo(() => {
    const chrono = [...runs].reverse();
    const out: Array<{ run: AgentRun; repeatCount: number }> = [];
    for (const item of chrono) {
      const current = liveRun && liveRun.id === item.id ? liveRun : item;
      const last = out[out.length - 1];
      if (last && last.run.task.trim() === current.task.trim()) {
        last.run = current;
        last.repeatCount += 1;
      } else {
        out.push({ run: current, repeatCount: 1 });
      }
    }
    return out;
  }, [runs, liveRun]);

  const activeInFlightRun = useMemo(
    () =>
      groupedRuns.find(
        (g) => g.run.status === "queued" || g.run.status === "running"
      )?.run ?? null,
    [groupedRuns]
  );

  // Esc collapses expanded steps
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setExpandedStepsByRun({});
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  // Auto-grow textarea (1 to ~6 lines)
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 144)}px`;
  }, [task]);

  // Smart auto-scroll when near bottom; otherwise show "New messages" pill
  useEffect(() => {
    const el = threadScrollRef.current;
    if (!el) return;
    if (isNearBottom) {
      el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
      setHasNewBelow(false);
    } else if (groupedRuns.length > 0) {
      setHasNewBelow(true);
    }
  }, [groupedRuns.length, activeInFlightRun?.steps.length, isNearBottom]);

  const handleThreadScroll = () => {
    const el = threadScrollRef.current;
    if (!el) return;
    const dist = el.scrollHeight - el.scrollTop - el.clientHeight;
    const near = dist < 80;
    setIsNearBottom(near);
    if (near) setHasNewBelow(false);
  };

  const insertSuggestion = (text: string) => {
    setTask(text);
    requestAnimationFrame(() => {
      const el = textareaRef.current;
      if (!el) return;
      el.focus();
      const bracketMatch = text.match(/\[[^\]]+\]|'Title'/);
      if (bracketMatch && bracketMatch.index != null) {
        el.setSelectionRange(
          bracketMatch.index,
          bracketMatch.index + bracketMatch[0].length
        );
      }
    });
  };

  const budgetPct = budget && budget.daily_limit > 0
    ? Math.max(0, Math.min(100, Math.round((budget.remaining_tokens / budget.daily_limit) * 100)))
    : 100;
  const budgetLow = budgetPct < 20;

  return (
    <div className="mx-auto max-w-7xl space-y-4 pb-6">
      {/* Header & Page Chrome */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0 space-y-1">
          <div className="flex items-center gap-2">
            <h1 className={TOKENS.type.pageTitle}>AI Agents & Workflows</h1>
            <button
              type="button"
              onClick={() => setShowPolicyNote((v) => !v)}
              title="Drafts are created automatically. Submitting and publishing happen only when you ask, and only after you confirm. Editors still approve every article."
              aria-label="Approval policy info"
              className="rounded-full p-1 text-neutral-600 hover:bg-neutral-100 hover:text-neutral-900 focus:outline-none focus:ring-2 focus:ring-brand-600/30"
            >
              <Info className="h-4 w-4" />
            </button>
          </div>
          <p className={TOKENS.type.meta}>
            {isAdmin
              ? "Admin operations with human-in-the-loop confirmation."
              : "Automated drafting and research with human-in-the-loop confirmation."}
          </p>
          {showPolicyNote && (
            <div className={`flex items-center justify-between gap-2 border border-brand-200 bg-brand-50/60 px-3 py-1.5 text-[13px] text-neutral-800 ${TOKENS.radius.sm}`}>
              <span>
                Drafts are created automatically. Submitting, publishing, and admin changes happen only after you confirm. Editors still approve every article.
              </span>
              <button
                type="button"
                onClick={() => setShowPolicyNote(false)}
                aria-label="Dismiss policy note"
                className="rounded p-0.5 text-neutral-600 hover:text-neutral-900"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {budget && (
            <div
              title={`${budget.remaining_tokens.toLocaleString()} / ${budget.daily_limit.toLocaleString()} tokens left today (${budgetPct}%)`}
              className="flex items-center gap-2 rounded-full border border-neutral-200 bg-white px-3 py-1.5"
            >
              <div className="h-1.5 w-24 overflow-hidden rounded-full bg-neutral-200">
                <div
                  className={`h-full rounded-full transition-all ${
                    budgetLow ? "bg-red-600" : "bg-brand-700"
                  }`}
                  style={{ width: `${budgetPct}%` }}
                />
              </div>
              <span className={`text-[12px] font-medium tabular-nums ${budgetLow ? "text-red-700" : "text-neutral-700"}`}>
                {budgetPct}% tokens
              </span>
            </div>
          )}

          <div className={`inline-flex border border-neutral-200 bg-neutral-50 p-1 ${TOKENS.radius.md}`}>
            {!isAdmin && (
              <button
                type="button"
                onClick={() => setActiveTab("my")}
                className={`px-3 py-1.5 text-[13px] font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-brand-600/30 ${TOKENS.radius.sm} ${
                  activeTabView === "my"
                    ? "bg-white text-neutral-900 shadow-sm"
                    : "text-neutral-700 hover:text-neutral-900"
                }`}
              >
                My Agents
              </button>
            )}
            {isAdmin && (
              <button
                type="button"
                onClick={() => setActiveTab("assistant")}
                className={`px-3 py-1.5 text-[13px] font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-brand-600/30 ${TOKENS.radius.sm} ${
                  activeTabView === "assistant"
                    ? "bg-white text-neutral-900 shadow-sm"
                    : "text-neutral-700 hover:text-neutral-900"
                }`}
              >
                Admin Assistant
              </button>
            )}
            <button
              type="button"
              onClick={() => setActiveTab("history")}
              className={`px-3 py-1.5 text-[13px] font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-brand-600/30 ${TOKENS.radius.sm} ${
                activeTabView === "history"
                  ? "bg-white text-neutral-900 shadow-sm"
                  : "text-neutral-700 hover:text-neutral-900"
              }`}
            >
              Run History
            </button>
            {isAdmin && (
              <button
                type="button"
                onClick={() => setActiveTab("oversight")}
                className={`px-3 py-1.5 text-[13px] font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-brand-600/30 ${TOKENS.radius.sm} ${
                  activeTabView === "oversight"
                    ? "bg-white text-neutral-900 shadow-sm"
                    : "text-neutral-700 hover:text-neutral-900"
                }`}
              >
                All Users&apos; Activity
              </button>
            )}
          </div>
        </div>
      </div>

      {!isAdmin && activeTabView === "my" && (
      <div className="flex flex-col gap-4 lg:h-[calc(100vh-12.5rem)] lg:min-h-[540px] lg:flex-row">
      {/* Chat-style Agent Thread + Merged Composer (Left, primary scroll inside thread) */}
      <div className={`relative flex min-h-0 flex-1 flex-col overflow-hidden border border-neutral-200 bg-white ${TOKENS.radius.lg} ${TOKENS.shadow}`}>
        {/* Thread messages */}
        <div
          ref={threadScrollRef}
          onScroll={handleThreadScroll}
          aria-live="polite"
          className="flex-1 space-y-6 overflow-y-auto bg-neutral-50/40 p-4 sm:p-6"
        >
          {groupedRuns.length === 0 ? (
            <div className="mx-auto flex max-w-lg flex-col items-center justify-center py-12 text-center">
              <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full border border-brand-200 bg-brand-50 text-brand-700">
                <Bot className="h-5 w-5" />
              </div>
              <h2 className={TOKENS.type.sectionTitle}>Start a conversation</h2>
              <p className={`mt-1 ${TOKENS.type.meta}`}>
                Ask the coordinator to draft articles, search knowledge, or{isAdmin ? " manage users and pending approvals" : " analyze media"}.
              </p>
              <div className="mt-5 flex flex-wrap justify-center gap-2">
                {(isAdmin ? ADMIN_EXAMPLE_TASKS.slice(0, 3) : EXAMPLE_TASKS.slice(0, 3)).map((ex) => (
                  <button
                    key={ex}
                    type="button"
                    onClick={() => insertSuggestion(ex)}
                    className={`border border-neutral-300 bg-white px-3 py-1.5 text-[13px] font-medium text-neutral-800 hover:border-brand-400 hover:bg-brand-50/40 focus:outline-none focus:ring-2 focus:ring-brand-600/30 ${TOKENS.radius.md}`}
                  >
                    {ex}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            groupedRuns.map(({ run: currentRun, repeatCount }) => {
                const blocks = Array.isArray(currentRun.result?.blocks)
                  ? (currentRun.result?.blocks as AgentResultBlock[])
                  : [];
                const isRunning =
                  currentRun.status === "queued" || currentRun.status === "running";
                const pa = currentRun.pending_action;
                const displayAgent = friendlyAgentName(currentRun.agent_name, agents);
                const stepsExpanded = !!expandedStepsByRun[currentRun.id];
                const stepCount = currentRun.plan?.length || currentRun.steps.length;
                const durLabel = formatDuration(currentRun.duration_ms);

                return (
                  <div key={currentRun.id} className="space-y-3">
                    {/* User bubble */}
                    <div className="flex flex-col items-end gap-1">
                      <div
                        className={`max-w-[70%] rounded-[16px] rounded-br-[4px] bg-brand-700 px-4 py-2.5 font-normal text-white ${TOKENS.type.body}`}
                      >
                        <p className="whitespace-pre-wrap">{currentRun.task}</p>
                      </div>
                      <div className="flex items-center gap-2 text-[12px] text-neutral-600">
                        <span>{formatRelativeTime(currentRun.created_at)}</span>
                        {repeatCount > 1 && (
                          <span className="rounded-full border border-neutral-200 bg-neutral-100 px-2 py-0.5 text-[11px] font-medium text-neutral-700">
                            ×{repeatCount}
                          </span>
                        )}
                      </div>
                    </div>

                    {/* Assistant bubble */}
                    <div className="flex justify-start">
                      <div className={`w-full max-w-[92%] space-y-3 border border-neutral-200 bg-white p-4 ${TOKENS.radius.lg} ${TOKENS.shadow}`}>
                        {/* Header: Avatar + Friendly Name + Small Badge + Time + Run again */}
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="inline-flex h-6 w-6 items-center justify-center rounded-full border border-brand-200 bg-brand-50 text-brand-700">
                              <Bot className="h-3.5 w-3.5" />
                            </span>
                            <span
                              title={currentRun.agent_name}
                              className="text-[14px] font-semibold text-neutral-900"
                            >
                              {displayAgent}
                            </span>
                            <RunStatusBadge status={currentRun.status} />
                            <span
                              title={new Date(currentRun.created_at).toLocaleString()}
                              className="text-[12px] text-neutral-600"
                            >
                              · {formatRelativeTime(currentRun.created_at)}
                            </span>
                          </div>
                          {!isRunning && (
                            <button
                              type="button"
                              onClick={() =>
                                submitMut.mutate({
                                  t: currentRun.task,
                                  a: selectedAgent || undefined,
                                  m: [],
                                })
                              }
                              className="inline-flex items-center gap-1 rounded-[8px] px-2 py-1 text-[12px] font-medium text-neutral-600 hover:bg-neutral-100 hover:text-neutral-900 focus:outline-none focus:ring-2 focus:ring-brand-600/30"
                            >
                              <RefreshCw className="h-3 w-3" />
                              Run again
                            </button>
                          )}
                        </div>

                        {/* Loading state */}
                        {isRunning && (
                          <div className={`flex items-center justify-between gap-3 border border-brand-200 bg-brand-50/40 px-3 py-2 text-[13px] text-brand-800 ${TOKENS.radius.md}`}>
                            <span className="inline-flex items-center gap-2">
                              <Loader2 className="h-3.5 w-3.5 animate-spin text-brand-700" />
                              {displayAgent} is working · Step {Math.max(1, currentRun.steps.length)}…
                            </span>
                            <button
                              type="button"
                              onClick={() => cancelMut.mutate(currentRun.id)}
                              className={`inline-flex items-center gap-1 border border-neutral-300 bg-white px-2.5 py-1 text-[12px] font-medium text-neutral-800 hover:border-red-300 hover:text-red-700 focus:outline-none focus:ring-2 focus:ring-brand-600/30 ${TOKENS.radius.sm}`}
                            >
                              <Square className="h-3 w-3" />
                              Stop
                            </button>
                          </div>
                        )}

                        {/* Typed result blocks */}
                        {blocks.length > 0 ? (
                          <div className="space-y-3">
                            {blocks.map((blk, bIdx) => {
                              if (blk.type === "user_table") {
                                return <UserTableBlock key={bIdx} rows={blk.rows} />;
                              }
                              if (blk.type === "approval_list") {
                                return <ApprovalListBlock key={bIdx} rows={blk.rows} />;
                              }
                              if (blk.type === "suggestions") {
                                return (
                                  <div key={bIdx} className="flex flex-wrap gap-1.5">
                                    {blk.items.map((item) => (
                                      <button
                                        key={item}
                                        type="button"
                                        onClick={() => insertSuggestion(item)}
                                        className={`border border-brand-200 bg-brand-50/50 px-2.5 py-1 text-left text-[12px] font-medium text-brand-800 hover:bg-brand-100 focus:outline-none focus:ring-2 focus:ring-brand-600/30 ${TOKENS.radius.sm}`}
                                      >
                                        {item}
                                      </button>
                                    ))}
                                  </div>
                                );
                              }
                              if (blk.type === "admin_redirect") {
                                return (
                                  <div key={bIdx}>
                                    <button
                                      type="button"
                                      onClick={() => {
                                        setActiveTab("assistant");
                                        setAssistantTask(blk.task);
                                        requestAnimationFrame(() =>
                                          assistantTextareaRef.current?.focus()
                                        );
                                      }}
                                      className={`inline-flex items-center gap-1.5 bg-brand-700 px-3.5 py-1.5 text-[13px] font-medium text-white hover:bg-brand-800 focus:outline-none focus:ring-2 focus:ring-brand-600/30 ${TOKENS.radius.sm}`}
                                    >
                                      <Bot className="h-3.5 w-3.5" />
                                      {blk.label || "Open Admin Assistant"}
                                    </button>
                                  </div>
                                );
                              }
                              if (blk.type === "confirmation") {
                                const cardStatus = pa?.status ?? "awaiting_confirmation";
                                return (
                                  <div
                                    key={bIdx}
                                    className={`space-y-2.5 border border-brand-200 bg-brand-50/60 p-3.5 text-[13px] ${TOKENS.radius.md}`}
                                  >
                                    <div className="flex items-start justify-between gap-2">
                                      <p className="font-semibold text-neutral-900">
                                        {blk.summary}
                                      </p>
                                      {cardStatus !== "awaiting_confirmation" && (
                                        <span
                                          className={`shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-medium capitalize ${
                                            cardStatus === "confirmed"
                                              ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                                              : "border-neutral-300 bg-neutral-100 text-neutral-700"
                                          }`}
                                        >
                                          {cardStatus === "confirmed" ? "Done" : cardStatus}
                                        </span>
                                      )}
                                    </div>
                                    <p className="text-neutral-700">
                                      {typeof pa?.payload_json?.next_steps === "string"
                                        ? pa.payload_json.next_steps
                                        : "Confirming will apply this change, notify affected users, and record it in the activity log."}
                                    </p>
                                    {actionError && cardStatus === "awaiting_confirmation" && (
                                      <p className="text-red-700">{actionError}</p>
                                    )}
                                    {cardStatus === "awaiting_confirmation" &&
                                      user?.is_active !== false && (
                                        <div className="flex items-center gap-2">
                                          <button
                                            type="button"
                                            disabled={confirmActionMut.isPending}
                                            onClick={() => confirmActionMut.mutate(blk.action_id)}
                                            className={`bg-brand-700 px-3.5 py-1.5 font-medium text-white hover:bg-brand-800 disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-brand-600/30 ${TOKENS.radius.sm}`}
                                          >
                                            {confirmActionMut.isPending ? "Confirming..." : "Confirm"}
                                          </button>
                                          <button
                                            type="button"
                                            disabled={cancelActionMut.isPending}
                                            onClick={() => cancelActionMut.mutate(blk.action_id)}
                                            className={`border border-neutral-300 bg-white px-3 py-1.5 font-medium text-neutral-800 hover:bg-neutral-50 focus:outline-none focus:ring-2 focus:ring-brand-600/30 ${TOKENS.radius.sm}`}
                                          >
                                            Cancel
                                          </button>
                                        </div>
                                      )}
                                  </div>
                                );
                              }
                              return (
                                <p key={bIdx} className={`whitespace-pre-line text-neutral-800 ${TOKENS.type.body}`}>
                                  {blk.text}
                                </p>
                              );
                            })}
                          </div>
                        ) : (
                          <>
                            {pa?.status === "awaiting_confirmation" &&
                              user?.is_active !== false && (
                                <div className={`space-y-3 border border-brand-200 bg-brand-50/60 p-4 text-[13px] ${TOKENS.radius.md}`}>
                                  <div className="flex items-start justify-between gap-3">
                                    <div className="flex items-start gap-3 min-w-0">
                                      {typeof currentRun.result?.cover_thumb_url === "string" && (
                                        <img
                                          src={currentRun.result.cover_thumb_url}
                                          alt={pa.content_title}
                                          className={`h-12 w-16 shrink-0 border border-brand-200 object-cover ${TOKENS.radius.sm}`}
                                        />
                                      )}
                                      <div className="min-w-0">
                                        <p className="font-semibold text-neutral-900">
                                          {pa.action === "publish"
                                            ? "Publish to the library"
                                            : pa.action === "approve"
                                            ? "Approve pending articles (Admin)"
                                            : "Submit for editor approval"}
                                        </p>
                                        <p className="mt-0.5 font-medium text-brand-800 truncate">
                                          {pa.content_title}
                                        </p>
                                      </div>
                                    </div>
                                    {pa.content_id && (
                                      <Link
                                        href={`/content/${pa.content_id}`}
                                        className={`inline-flex shrink-0 items-center gap-1 border border-neutral-300 bg-white px-2.5 py-1 text-[12px] font-medium text-neutral-800 hover:bg-neutral-50 ${TOKENS.radius.sm}`}
                                      >
                                        Open draft in editor
                                        <ExternalLink className="h-3 w-3" />
                                      </Link>
                                    )}
                                  </div>
                                  {actionError && <p className="text-red-700">{actionError}</p>}
                                  <div className="flex items-center gap-2">
                                    <button
                                      type="button"
                                      disabled={confirmActionMut.isPending}
                                      onClick={() => confirmActionMut.mutate(pa.id)}
                                      className={`bg-brand-700 px-3.5 py-1.5 font-medium text-white hover:bg-brand-800 disabled:opacity-50 ${TOKENS.radius.sm}`}
                                    >
                                      {confirmActionMut.isPending ? "Confirming..." : "Confirm"}
                                    </button>
                                    <button
                                      type="button"
                                      disabled={cancelActionMut.isPending}
                                      onClick={() => cancelActionMut.mutate(pa.id)}
                                      className={`border border-neutral-300 bg-white px-3 py-1.5 font-medium text-neutral-800 hover:bg-neutral-50 ${TOKENS.radius.sm}`}
                                    >
                                      Cancel
                                    </button>
                                  </div>
                                </div>
                              )}
                            {currentRun.result && typeof currentRun.result.summary === "string" && (
                              <div className={`space-y-2.5 border border-neutral-200 bg-neutral-50/70 p-3.5 text-neutral-800 ${TOKENS.radius.md}`}>
                                <div className="flex items-start gap-2">
                                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
                                  <div className="min-w-0 flex-1 space-y-1">
                                    {typeof currentRun.result.draft_title === "string" &&
                                      typeof currentRun.result.draft_id === "string" && (
                                        <Link
                                          href={`/content/${currentRun.result.draft_id}`}
                                          className="block text-[15px] font-semibold text-neutral-900 hover:text-brand-800 hover:underline"
                                        >
                                          {currentRun.result.draft_title}
                                        </Link>
                                      )}
                                    <p className={`whitespace-pre-line text-neutral-700 ${TOKENS.type.body}`}>
                                      {currentRun.result.summary.replace(/^[✓✕]\s*/gm, "")}
                                    </p>
                                  </div>
                                </div>
                                <div className="flex flex-wrap items-center gap-2 pt-1">
                                  {typeof currentRun.result.draft_id === "string" && (
                                    <Link
                                      href={`/content/${currentRun.result.draft_id}`}
                                      className={`inline-flex items-center gap-1.5 border border-neutral-300 bg-white px-3 py-1.5 text-[13px] font-medium text-neutral-800 hover:bg-neutral-100 ${TOKENS.radius.sm}`}
                                    >
                                      <ExternalLink className="h-3.5 w-3.5" />
                                      Open draft in editor
                                    </Link>
                                  )}
                                  {typeof currentRun.result.cover_image_url === "string" && (
                                    <a
                                      href={currentRun.result.cover_image_url}
                                      target="_blank"
                                      rel="noreferrer"
                                      className={`inline-flex items-center gap-1.5 border border-neutral-300 bg-white px-3 py-1.5 text-[13px] font-medium text-neutral-800 hover:bg-neutral-100 ${TOKENS.radius.sm}`}
                                    >
                                      <ExternalLink className="h-3.5 w-3.5" />
                                      View cover
                                    </a>
                                  )}
                                  <button
                                    type="button"
                                    onClick={async () => {
                                      await navigator.clipboard.writeText(
                                        String(currentRun.result?.summary ?? "")
                                      );
                                      setCopiedRunId(currentRun.id);
                                      setTimeout(() => setCopiedRunId(null), 1500);
                                    }}
                                    className={`inline-flex items-center gap-1.5 border border-neutral-300 bg-white px-3 py-1.5 text-[13px] font-medium text-neutral-800 hover:bg-neutral-100 ${TOKENS.radius.sm}`}
                                  >
                                    {copiedRunId === currentRun.id ? (
                                      <Check className="h-3.5 w-3.5 text-emerald-700" />
                                    ) : (
                                      <Copy className="h-3.5 w-3.5" />
                                    )}
                                    {copiedRunId === currentRun.id ? "Copied" : "Copy"}
                                  </button>
                                </div>
                              </div>
                            )}
                          </>
                        )}

                        {/* Error state */}
                        {currentRun.error && (
                          <div className={`flex items-center justify-between gap-3 border border-red-200 bg-red-50 p-3 text-[13px] text-red-800 ${TOKENS.radius.md}`}>
                            <span>{currentRun.error}</span>
                            <button
                              type="button"
                              disabled={retryMut.isPending}
                              onClick={() => retryMut.mutate({ id: currentRun.id })}
                              className={`inline-flex shrink-0 items-center gap-1 border border-red-300 bg-white px-2.5 py-1 text-[12px] font-medium text-red-800 hover:bg-red-100 ${TOKENS.radius.sm}`}
                            >
                              <RefreshCw className="h-3 w-3" />
                              Retry
                            </button>
                          </div>
                        )}

                        {/* Retry cover / failed steps */}
                        {(currentRun.status === "partial" || currentRun.status === "failed") && (
                          <div className="flex flex-wrap items-center gap-2 text-[13px]">
                            {currentRun.plan?.some(
                              (s) => s.action === "attach_cover" && s.status === "failed"
                            ) && (
                              <>
                                <input
                                  ref={retryCoverInputRef}
                                  type="file"
                                  accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                                  className="hidden"
                                  onChange={(e) => {
                                    void handleRetryWithCover(currentRun.id, e.target.files);
                                    e.target.value = "";
                                  }}
                                />
                                <button
                                  type="button"
                                  disabled={uploadingFiles || retryMut.isPending}
                                  onClick={() => retryCoverInputRef.current?.click()}
                                  className={`inline-flex items-center gap-1 border border-brand-300 bg-white px-2.5 py-1 text-[12px] font-medium text-brand-800 hover:bg-brand-50 disabled:opacity-50 ${TOKENS.radius.sm}`}
                                >
                                  <ImagePlus className="h-3 w-3" />
                                  Upload cover image
                                </button>
                              </>
                            )}
                            <button
                              type="button"
                              disabled={retryMut.isPending}
                              onClick={() => retryMut.mutate({ id: currentRun.id })}
                              className={`inline-flex items-center gap-1 border border-brand-300 bg-brand-50 px-2.5 py-1 text-[12px] font-medium text-brand-800 hover:bg-brand-100 disabled:opacity-50 ${TOKENS.radius.sm}`}
                            >
                              <RefreshCw className="h-3 w-3" />
                              Retry failed steps
                            </button>
                          </div>
                        )}

                        {/* Lighter collapsible Steps timeline */}
                        {stepCount > 0 && (
                          <div>
                            <button
                              type="button"
                              aria-expanded={stepsExpanded}
                              onClick={() =>
                                setExpandedStepsByRun((prev) => ({
                                  ...prev,
                                  [currentRun.id]: !prev[currentRun.id],
                                }))
                              }
                              className="inline-flex items-center gap-1 text-[12px] font-medium text-neutral-600 hover:text-neutral-900 focus:outline-none focus:underline"
                            >
                              {stepsExpanded ? (
                                <ChevronDown className="h-3.5 w-3.5" />
                              ) : (
                                <ChevronRight className="h-3.5 w-3.5" />
                              )}
                              {stepsExpanded ? "Hide" : "Show"} {stepCount}{" "}
                              {stepCount === 1 ? "step" : "steps"}
                              {durLabel ? ` · ${durLabel}` : ""}
                            </button>
                            {stepsExpanded && (
                              <ol className="mt-2 space-y-2 border-l-2 border-neutral-200 pl-3.5">
                                {currentRun.plan && currentRun.plan.length > 0
                                  ? currentRun.plan.map((ps) => (
                                      <li key={ps.step_id} className="text-[12px]">
                                        <div className="flex items-center justify-between gap-2">
                                          <span className="font-medium text-neutral-900 capitalize">
                                            {ps.action.replace(/_/g, " ")}
                                          </span>
                                          <span className="text-neutral-600">
                                            {friendlyAgentName(ps.agent, agents)} ·{" "}
                                            <span className="capitalize">{ps.status.replace(/_/g, " ")}</span>
                                          </span>
                                        </div>
                                        {ps.detail && (
                                          <p className="text-neutral-600">{ps.detail}</p>
                                        )}
                                      </li>
                                    ))
                                  : currentRun.steps.map((st, idx) => (
                                      <li key={idx} className="text-[12px]">
                                        <span className="font-medium capitalize text-neutral-900">
                                          {st.step}:
                                        </span>{" "}
                                        <span className="text-neutral-700">{st.detail}</span>
                                      </li>
                                    ))}
                              </ol>
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })
          )}
        </div>

        {/* "New messages" pill when user scrolled up */}
        {hasNewBelow && (
          <div className="pointer-events-none absolute inset-x-0 bottom-[112px] flex justify-center">
            <button
              type="button"
              onClick={() => {
                const el = threadScrollRef.current;
                if (el) {
                  el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
                  setHasNewBelow(false);
                }
              }}
              className="pointer-events-auto inline-flex items-center gap-1 rounded-full border border-brand-300 bg-white px-3 py-1 text-[12px] font-medium text-brand-800 shadow-md hover:bg-brand-50"
            >
              <ArrowDown className="h-3 w-3" />
              New messages
            </button>
          </div>
        )}

        {/* Merged Composer */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!task.trim()) return;
            submitMut.mutate({
              t: task.trim(),
              a: selectedAgent || undefined,
              m: attachedMedia.map((m) => m.id),
            });
          }}
          className="sticky bottom-0 space-y-2 border-t border-neutral-200 bg-white p-3 sm:p-4"
        >
          {/* Single-row horizontal suggestions (hidden once messages exist unless toggled) */}
          {(groupedRuns.length === 0 || showSuggestions) && (
            <div className="flex items-center gap-1.5 overflow-x-auto pb-1">
              {(isAdmin ? ADMIN_EXAMPLE_TASKS : EXAMPLE_TASKS).slice(0, 4).map((ex) => (
                <button
                  key={ex}
                  type="button"
                  onClick={() => insertSuggestion(ex)}
                  className={`shrink-0 border border-neutral-300 bg-neutral-50 px-2.5 py-1 text-[12px] font-medium text-neutral-700 hover:border-brand-400 hover:bg-brand-50/40 focus:outline-none focus:ring-2 focus:ring-brand-600/30 ${TOKENS.radius.sm}`}
                >
                  {ex}
                </button>
              ))}
            </div>
          )}

          {/* One rounded container holding attachments + textarea + bottom toolbar */}
          <div className={`border border-neutral-300 bg-neutral-50/60 p-2.5 focus-within:border-brand-700 focus-within:bg-white focus-within:shadow-[0_0_0_3px_rgba(111,66,34,0.15)] ${TOKENS.radius.lg}`}>
            {attachedMedia.length > 0 && (
              <div className="mb-2 flex flex-wrap gap-1.5">
                {attachedMedia.map((m) => (
                  <span
                    key={m.id}
                    className={`inline-flex items-center gap-1 border border-brand-200 bg-brand-50/70 px-2 py-0.5 text-[12px] text-neutral-800 ${TOKENS.radius.sm}`}
                  >
                    <span className="max-w-[140px] truncate">{m.filename}</span>
                    <button
                      type="button"
                      aria-label={`Remove ${m.filename}`}
                      onClick={() =>
                        setAttachedMedia((prev) => prev.filter((item) => item.id !== m.id))
                      }
                      className="rounded p-0.5 text-neutral-600 hover:text-neutral-900"
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </span>
                ))}
              </div>
            )}

            <textarea
              ref={textareaRef}
              rows={1}
              value={task}
              onChange={(e) => setTask(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "ArrowUp" && !task.trim() && groupedRuns.length > 0) {
                  e.preventDefault();
                  setTask(groupedRuns[groupedRuns.length - 1].run.task);
                  return;
                }
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  if (task.trim().length >= 3 && !submitMut.isPending && !uploadingFiles) {
                    submitMut.mutate({
                      t: task.trim(),
                      a: selectedAgent || undefined,
                      m: attachedMedia.map((m) => m.id),
                    });
                  }
                }
              }}
              placeholder="Ask an agent…"
              className={`chat-textarea max-h-[144px] w-full resize-none bg-transparent px-1.5 py-1 text-neutral-900 placeholder:text-neutral-500 focus:outline-none ${TOKENS.type.body}`}
            />

            <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-neutral-200/80 pt-2">
              <div className="flex flex-wrap items-center gap-1.5">
                <input
                  ref={photoInputRef}
                  type="file"
                  accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                  multiple
                  className="hidden"
                  onChange={(e) => {
                    void handleAttachFiles(e.target.files);
                    e.target.value = "";
                  }}
                />
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf,.txt,.jpg,.jpeg,.png,.webp,application/pdf,text/plain,image/jpeg,image/png,image/webp"
                  multiple
                  className="hidden"
                  onChange={(e) => {
                    void handleAttachFiles(e.target.files);
                    e.target.value = "";
                  }}
                />
                <button
                  type="button"
                  disabled={uploadingFiles || attachedMedia.length >= 5}
                  onClick={() => photoInputRef.current?.click()}
                  title="Add Photo"
                  aria-label="Add Photo"
                  className={`inline-flex items-center gap-1 border border-neutral-200 bg-white px-2 py-1 text-[12px] font-medium text-neutral-700 hover:border-brand-300 hover:text-neutral-900 disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-brand-600/30 ${TOKENS.radius.sm}`}
                >
                  <ImagePlus className="h-3.5 w-3.5 text-brand-700" />
                  <span className="hidden sm:inline">Photo</span>
                </button>
                <button
                  type="button"
                  disabled={uploadingFiles || attachedMedia.length >= 5}
                  onClick={() => fileInputRef.current?.click()}
                  title="Add File (PDF / TXT)"
                  aria-label="Add File"
                  className={`inline-flex items-center gap-1 border border-neutral-200 bg-white px-2 py-1 text-[12px] font-medium text-neutral-700 hover:border-brand-300 hover:text-neutral-900 disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-brand-600/30 ${TOKENS.radius.sm}`}
                >
                  <Paperclip className="h-3.5 w-3.5 text-brand-700" />
                  <span className="hidden sm:inline">File</span>
                </button>
                <select
                  value={selectedAgent}
                  onChange={(e) => setSelectedAgent(e.target.value)}
                  aria-label="Agent Selection"
                  className={`border border-neutral-200 bg-white px-2 py-1 text-[12px] font-medium text-neutral-800 focus:outline-none focus:ring-2 focus:ring-brand-600/30 ${TOKENS.radius.sm}`}
                >
                  <option value="">Coordinator (Auto)</option>
                  {agents
                    .filter((a) => a.name !== "workflow_coordinator_agent")
                    .map((a) => (
                      <option key={a.name} value={a.name}>
                        {a.display_name}
                      </option>
                    ))}
                </select>
                {groupedRuns.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setShowSuggestions((v) => !v)}
                    className={`inline-flex items-center gap-1 border border-neutral-200 bg-white px-2 py-1 text-[12px] font-medium text-neutral-700 hover:bg-neutral-100 focus:outline-none focus:ring-2 focus:ring-brand-600/30 ${TOKENS.radius.sm}`}
                  >
                    <Sparkles className="h-3 w-3 text-brand-700" />
                    Suggestions
                  </button>
                )}
              </div>

              {activeInFlightRun ? (
                <button
                  type="button"
                  onClick={() => cancelMut.mutate(activeInFlightRun.id)}
                  className={`inline-flex items-center gap-1.5 bg-neutral-800 px-3.5 py-1.5 text-[13px] font-medium text-white hover:bg-neutral-900 focus:outline-none focus:ring-2 focus:ring-brand-600/30 ${TOKENS.radius.md}`}
                >
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  Stop
                </button>
              ) : (
                <button
                  type="submit"
                  disabled={submitMut.isPending || uploadingFiles || task.trim().length < 3}
                  className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 text-[13px] font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-brand-600/30 ${TOKENS.radius.md} ${
                    task.trim().length >= 3 && !submitMut.isPending && !uploadingFiles
                      ? "bg-brand-700 text-white hover:bg-brand-800"
                      : "bg-neutral-200 text-neutral-500 cursor-not-allowed"
                  }`}
                >
                  <Send className="h-3.5 w-3.5" />
                  {uploadingFiles ? "Uploading…" : submitMut.isPending ? "Sending…" : "Send"}
                </button>
              )}
            </div>
          </div>

          <div className="flex items-center justify-between text-[12px] text-neutral-600">
            <span>Enter to send · Shift+Enter for new line</span>
            {submitError && <span className="text-red-700">{submitError}</span>}
          </div>
        </form>
      </div>

      {/* Agents Sidebar (Right, ~260px on desktop, hidden below 1024px where dropdown is used) */}
      <aside className={`hidden shrink-0 flex-col gap-2 overflow-y-auto border border-neutral-200 bg-white p-3 lg:flex lg:w-[260px] ${TOKENS.radius.lg} ${TOKENS.shadow}`}>
        <p className="px-1 text-[12px] font-semibold uppercase tracking-wide text-neutral-600">
          Agents ({agents.length})
        </p>
        {agents.map((ag) => {
          const isSelected =
            selectedAgent === ag.name ||
            (!selectedAgent && ag.name === "workflow_coordinator_agent");
          const isExpanded = expandedAgentInfo === ag.name;
          const isNormal = ag.status === "active";
          return (
            <div
              key={ag.name}
              className={`border transition-colors ${TOKENS.radius.md} ${
                isSelected
                  ? "border-brand-300 border-l-4 border-l-brand-700 bg-brand-50/60"
                  : "border-neutral-200 bg-white hover:border-brand-200"
              }`}
            >
              <button
                type="button"
                title={ag.description}
                onClick={() => {
                  setSelectedAgent(
                    ag.name === "workflow_coordinator_agent" ? "" : ag.name
                  );
                  setExpandedAgentInfo((prev) => (prev === ag.name ? null : ag.name));
                }}
                className="flex w-full items-start gap-2.5 p-2.5 text-left focus:outline-none focus:ring-2 focus:ring-brand-600/30"
              >
                <Bot className="mt-0.5 h-4 w-4 shrink-0 text-brand-700" />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-1.5">
                    <span className="truncate text-[13px] font-semibold text-neutral-900">
                      {ag.display_name}
                    </span>
                    {isNormal ? (
                      <span
                        title="Active"
                        className="h-2 w-2 shrink-0 rounded-full bg-emerald-600"
                      />
                    ) : (
                      <span className="shrink-0 rounded-full border border-amber-300 bg-amber-50 px-1.5 py-0.5 text-[10px] font-medium text-amber-800">
                        {ag.status}
                      </span>
                    )}
                  </div>
                  <p className={`mt-0.5 text-[12px] text-neutral-600 ${isExpanded ? "" : "line-clamp-1"}`}>
                    {ag.description}
                  </p>
                </div>
              </button>
            </div>
          );
        })}
      </aside>
      </div>
      )}

      {activeTabView === "history" && (
      <div className={`border border-neutral-200 bg-white ${TOKENS.radius.lg} ${TOKENS.shadow}`}>
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-neutral-200 px-5 py-4">
          <h2 className="text-base font-semibold text-neutral-900">
            {isAdmin ? "Run History" : "My Run History"}
          </h2>
          <div className="flex gap-2">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-xl border border-neutral-200 bg-neutral-50 px-3 py-1.5 text-xs"
            >
              <option value="">All statuses</option>
              <option value="succeeded">Succeeded</option>
              <option value="partial">Partial</option>
              <option value="running">Running</option>
              <option value="blocked">Blocked</option>
              <option value="failed">Failed</option>
              <option value="cancelled">Cancelled</option>
            </select>
            <select
              value={agentFilter}
              onChange={(e) => setAgentFilter(e.target.value)}
              className="rounded-xl border border-neutral-200 bg-neutral-50 px-3 py-1.5 text-xs"
            >
              <option value="">All agents</option>
              {agents.map((a) => (
                <option key={a.name} value={a.name}>
                  {a.display_name}
                </option>
              ))}
            </select>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-neutral-200 bg-neutral-50 text-neutral-500">
              <tr>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Agent</th>
                <th className="px-5 py-3">Task</th>
                <th className="px-5 py-3">Time</th>
                <th className="px-5 py-3 text-right">Duration</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-100">
              {runs.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-10 text-center text-neutral-400">
                    No agent runs yet.
                  </td>
                </tr>
              ) : (
                runs.map((r) => (
                  <tr
                    key={r.id}
                    onClick={() => setDrawerRunId(r.id)}
                    className="cursor-pointer hover:bg-neutral-50"
                  >
                    <td className="px-5 py-3">
                      <RunStatusBadge status={r.status} />
                    </td>
                    <td className="px-5 py-3 font-medium text-neutral-800">
                      {friendlyAgentName(r.agent_name, agents)}
                    </td>
                    <td className="max-w-md truncate px-5 py-3 text-neutral-600">
                      <span>{r.task}</span>
                      {typeof r.result?.draft_status === "string" && (
                        <span className="ml-2 rounded-full border border-neutral-200 bg-neutral-50 px-2 py-0.5 text-[10px] capitalize text-neutral-600">
                          {r.result.draft_status.replace("_", " ")}
                        </span>
                      )}
                    </td>
                    <td className="px-5 py-3 text-neutral-500">
                      {new Date(r.created_at).toLocaleString()}
                    </td>
                    <td className="px-5 py-3 text-right text-neutral-500">
                      {r.duration_ms != null ? `${r.duration_ms} ms` : "—"}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
      )}

      {isAdmin && activeTabView === "assistant" && (
        <div className={`flex h-[calc(100vh-12.5rem)] min-h-[540px] flex-col overflow-hidden border border-neutral-200 bg-white ${TOKENS.radius.lg} ${TOKENS.shadow}`}>
          <div className="flex items-center justify-between border-b border-neutral-200 px-5 py-3">
            <div className="flex items-center gap-2">
              <Bot className="h-4 w-4 text-brand-700" />
              <h2 className="text-[15px] font-semibold text-neutral-900">
                Admin Assistant
              </h2>
              <span className="rounded-full border border-brand-200 bg-brand-50 px-2 py-0.5 text-[11px] font-medium text-brand-800">
                Admins only
              </span>
            </div>
            <span className={TOKENS.type.meta}>
              Users, roles &amp; pending approvals
            </span>
          </div>

          <div
            aria-live="polite"
            className="flex-1 space-y-6 overflow-y-auto bg-neutral-50/40 p-4 sm:p-6"
          >
            {(adminAssistantHistory?.items ?? []).length === 0 ? (
              <div className="mx-auto flex max-w-lg flex-col items-center justify-center py-12 text-center">
                <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full border border-brand-200 bg-brand-50 text-brand-700">
                  <Bot className="h-5 w-5" />
                </div>
                <h3 className={TOKENS.type.sectionTitle}>Admin Assistant</h3>
                <p className={`mt-1 ${TOKENS.type.meta}`}>
                  List users, change roles (Author ↔ Editor), and approve or reject pending articles with confirmation.
                </p>
              </div>
            ) : (
              [...(adminAssistantHistory?.items ?? [])].reverse().map((runItem) => {
                const blocks = Array.isArray(runItem.result?.blocks)
                  ? (runItem.result?.blocks as AgentResultBlock[])
                  : [];
                const pa = runItem.pending_action;
                const stepCount = runItem.plan?.length || runItem.steps.length;
                const durLabel = formatDuration(runItem.duration_ms);
                const stepsExpanded = !!expandedStepsByRun[runItem.id];

                return (
                  <div key={runItem.id} className="space-y-3">
                    <div className="flex flex-col items-end gap-1">
                      <div className={`max-w-[70%] rounded-[16px] rounded-br-[4px] bg-brand-700 px-4 py-2.5 font-normal text-white ${TOKENS.type.body}`}>
                        <p className="whitespace-pre-wrap">{runItem.task}</p>
                      </div>
                      <span className="text-[12px] text-neutral-600">
                        {formatRelativeTime(runItem.created_at)}
                      </span>
                    </div>

                    <div className="flex justify-start">
                      <div className={`w-full max-w-[92%] space-y-3 border border-neutral-200 bg-white p-4 ${TOKENS.radius.lg} ${TOKENS.shadow}`}>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="inline-flex h-6 w-6 items-center justify-center rounded-full border border-brand-200 bg-brand-50 text-brand-700">
                            <Bot className="h-3.5 w-3.5" />
                          </span>
                          <span title="admin_assistant_agent" className="text-[14px] font-semibold text-neutral-900">
                            Admin Assistant
                          </span>
                          <RunStatusBadge status={runItem.status} />
                          <span className="text-[12px] text-neutral-600">
                            · {formatRelativeTime(runItem.created_at)}
                          </span>
                        </div>

                        <div className="space-y-3">
                          {blocks.map((blk, bIdx) => {
                            if (blk.type === "user_table") {
                              return <UserTableBlock key={bIdx} rows={blk.rows} />;
                            }
                            if (blk.type === "approval_list") {
                              return <ApprovalListBlock key={bIdx} rows={blk.rows} />;
                            }
                            if (blk.type === "confirmation") {
                              const cardStatus = pa?.status ?? "awaiting_confirmation";
                              return (
                                <div
                                  key={bIdx}
                                  className={`space-y-2.5 border border-brand-200 bg-brand-50/60 p-3.5 text-[13px] ${TOKENS.radius.md}`}
                                >
                                  <div className="flex items-start justify-between gap-2">
                                    <p className="font-semibold text-neutral-900">{blk.summary}</p>
                                    {cardStatus !== "awaiting_confirmation" && (
                                      <span
                                        className={`shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-medium capitalize ${
                                          cardStatus === "confirmed"
                                            ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                                            : "border-neutral-300 bg-neutral-100 text-neutral-700"
                                        }`}
                                      >
                                        {cardStatus === "confirmed" ? "Done" : cardStatus}
                                      </span>
                                    )}
                                  </div>
                                  <p className="text-neutral-700">
                                    {typeof pa?.payload_json?.next_steps === "string"
                                      ? pa.payload_json.next_steps
                                      : "Confirming will apply this change, notify affected users, and record it in the activity log."}
                                  </p>
                                  {cardStatus === "awaiting_confirmation" && (
                                    <div className="flex items-center gap-2">
                                      <button
                                        type="button"
                                        disabled={adminConfirmMut.isPending}
                                        onClick={() => adminConfirmMut.mutate(blk.action_id)}
                                        className={`bg-brand-700 px-3.5 py-1.5 font-medium text-white hover:bg-brand-800 disabled:opacity-50 ${TOKENS.radius.sm}`}
                                      >
                                        {adminConfirmMut.isPending ? "Confirming..." : "Confirm"}
                                      </button>
                                      <button
                                        type="button"
                                        disabled={adminCancelMut.isPending}
                                        onClick={() => adminCancelMut.mutate(blk.action_id)}
                                        className={`border border-neutral-300 bg-white px-3 py-1.5 font-medium text-neutral-800 hover:bg-neutral-50 ${TOKENS.radius.sm}`}
                                      >
                                        Cancel
                                      </button>
                                    </div>
                                  )}
                                </div>
                              );
                            }
                            return (
                              <p key={bIdx} className={`whitespace-pre-line text-neutral-800 ${TOKENS.type.body}`}>
                                {"text" in blk ? blk.text : ""}
                              </p>
                            );
                          })}
                        </div>

                        {stepCount > 0 && (
                          <div>
                            <button
                              type="button"
                              aria-expanded={stepsExpanded}
                              onClick={() =>
                                setExpandedStepsByRun((prev) => ({
                                  ...prev,
                                  [runItem.id]: !prev[runItem.id],
                                }))
                              }
                              className="inline-flex items-center gap-1 text-[12px] font-medium text-neutral-600 hover:text-neutral-900"
                            >
                              {stepsExpanded ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
                              {stepsExpanded ? "Hide" : "Show"} {stepCount} {stepCount === 1 ? "step" : "steps"}
                              {durLabel ? ` · ${durLabel}` : ""}
                            </button>
                            {stepsExpanded && (
                              <ol className="mt-2 space-y-1.5 border-l-2 border-neutral-200 pl-3.5 text-[12px]">
                                {runItem.steps.map((st, idx) => (
                                  <li key={idx}>
                                    <span className="font-medium capitalize text-neutral-900">{st.step}:</span>{" "}
                                    <span className="text-neutral-700">{st.detail}</span>
                                  </li>
                                ))}
                              </ol>
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })
            )}

            {adminChatMut.isPending && (
              <div className="flex justify-start">
                <div className={`inline-flex items-center gap-2 border border-brand-200 bg-brand-50/40 px-3.5 py-2 text-[13px] text-brand-800 ${TOKENS.radius.md}`}>
                  <Loader2 className="h-3.5 w-3.5 animate-spin text-brand-700" />
                  Admin Assistant is working…
                </div>
              </div>
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!assistantTask.trim()) return;
              adminChatMut.mutate(assistantTask.trim());
            }}
            className="sticky bottom-0 space-y-2 border-t border-neutral-200 bg-white p-3 sm:p-4"
          >
            <div className="flex items-center gap-1.5 overflow-x-auto pb-1">
              {ADMIN_EXAMPLE_TASKS.map((ex) => (
                <button
                  key={ex}
                  type="button"
                  onClick={() => {
                    setAssistantTask(ex);
                    requestAnimationFrame(() => {
                      const el = assistantTextareaRef.current;
                      if (!el) return;
                      el.focus();
                      const m = ex.match(/\[[^\]]+\]/);
                      if (m && m.index != null) {
                        el.setSelectionRange(m.index, m.index + m[0].length);
                      }
                    });
                  }}
                  className={`shrink-0 border border-neutral-300 bg-neutral-50 px-2.5 py-1 text-[12px] font-medium text-neutral-700 hover:border-brand-400 hover:bg-brand-50/40 ${TOKENS.radius.sm}`}
                >
                  {ex}
                </button>
              ))}
            </div>

            <div className={`flex items-end gap-2 border border-neutral-300 bg-neutral-50/60 p-2.5 focus-within:border-brand-700 focus-within:bg-white focus-within:shadow-[0_0_0_3px_rgba(111,66,34,0.15)] ${TOKENS.radius.lg}`}>
              <textarea
                ref={assistantTextareaRef}
                rows={1}
                value={assistantTask}
                onChange={(e) => setAssistantTask(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    if (assistantTask.trim() && !adminChatMut.isPending) {
                      adminChatMut.mutate(assistantTask.trim());
                    }
                  }
                }}
                placeholder="Ask Admin Assistant…"
                className={`chat-textarea max-h-[144px] flex-1 resize-none bg-transparent px-1.5 py-1 text-neutral-900 placeholder:text-neutral-500 focus:outline-none ${TOKENS.type.body}`}
              />
              <button
                type="submit"
                disabled={adminChatMut.isPending || !assistantTask.trim()}
                className={`inline-flex shrink-0 items-center gap-1.5 px-3.5 py-1.5 text-[13px] font-medium transition-colors ${TOKENS.radius.md} ${
                  assistantTask.trim() && !adminChatMut.isPending
                    ? "bg-brand-700 text-white hover:bg-brand-800"
                    : "cursor-not-allowed bg-neutral-200 text-neutral-500"
                }`}
              >
                <Send className="h-3.5 w-3.5" />
                {adminChatMut.isPending ? "Sending…" : "Send"}
              </button>
            </div>
            <div className="flex items-center justify-between text-[12px] text-neutral-600">
              <span>Enter to send · Shift+Enter for new line</span>
              {assistantError && <span className="text-red-700">{assistantError}</span>}
            </div>
          </form>
        </div>
      )}

      {/* Admin Oversight Tab (Read-Only) */}
      {isAdmin && activeTabView === "oversight" && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-neutral-200 bg-white px-5 py-4">
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-base font-semibold text-neutral-900">
                  All Users&apos; Activity
                </h2>
                <span className="rounded-full border border-neutral-200 bg-neutral-100 px-2.5 py-0.5 text-[11px] font-medium text-neutral-700">
                  Read-only
                </span>
              </div>
              <p className="mt-0.5 text-xs text-neutral-500">
                Cross-user monitoring, token usage aggregates, and audit-logged run inspection. No cancel, retry, or confirm actions.
              </p>
            </div>
          </div>

          {monitoring && (
            <div className="rounded-2xl border border-neutral-200 bg-white p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-base font-semibold text-neutral-900">
                  Admin AI Monitoring
                </h3>
                <div className="flex flex-wrap gap-4 text-xs text-neutral-600">
                  <span>Blocked: <strong>{monitoring.blocked_runs_count ?? 0}</strong></span>
                  <span>p50 latency: <strong>{monitoring.latency_p50_ms} ms</strong></span>
                  <span>p95 latency: <strong>{monitoring.latency_p95_ms} ms</strong></span>
                </div>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                {Object.entries(monitoring.error_rates_by_agent).map(([ag, rate]) => (
                  <div key={ag} className="rounded-xl border border-neutral-200 bg-neutral-50 p-3">
                    <p className="truncate font-medium text-neutral-700">{ag}</p>
                    <p className="mt-1 text-base font-semibold text-neutral-900">
                      {rate}% error rate
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {usage && (() => {
            const totalCost = usage.total_cost_usd ?? 0;
            const monthlyBudget = usage.monthly_budget_usd ?? 0;
            const cacheRate =
              (usage.total_tokens ?? 0) > 0
                ? Math.round(((usage.total_cached_tokens ?? 0) / usage.total_tokens) * 100)
                : 0;
            const budgetAlert = monthlyBudget > 0 && totalCost >= monthlyBudget * 0.8;
            const featureEntries = Object.entries(usage.by_feature ?? {}).sort(
              (a, b) => (b[1].cost_usd ?? 0) - (a[1].cost_usd ?? 0)
            );
            const modelEntries = Object.entries(usage.by_model ?? {}).sort(
              (a, b) => (b[1].cost_usd ?? 0) - (a[1].cost_usd ?? 0)
            );
            return (
              <div className="rounded-2xl border border-neutral-200 bg-white p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-base font-semibold text-neutral-900">
                    AI Usage &amp; Cost (Last 30 Days)
                  </h3>
                  <div className="flex flex-wrap gap-4 text-xs text-neutral-600">
                    <span>Est. Cost: <strong>${totalCost.toFixed(4)}</strong></span>
                    <span>Cache Hit: <strong>{cacheRate}%</strong></span>
                    <span>Retries: <strong>{usage.retry_count ?? 0}</strong></span>
                    <span>Fallbacks: <strong>{usage.fallback_count ?? 0}</strong></span>
                  </div>
                </div>
                {budgetAlert && (
                  <div className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                    Monthly AI spend (${totalCost.toFixed(2)}) has reached 80% of the ${monthlyBudget.toFixed(2)} monthly budget.
                  </div>
                )}
                <div className="grid grid-cols-1 gap-4 lg:grid-cols-2 text-xs">
                  <div className="rounded-xl border border-neutral-200 bg-neutral-50 p-3 space-y-2">
                    <p className="font-semibold text-neutral-700">By Feature</p>
                    {featureEntries.length === 0 ? (
                      <p className="text-neutral-500">No recorded LLM calls yet.</p>
                    ) : (
                      featureEntries.slice(0, 6).map(([feat, stats]) => (
                        <div key={feat} className="flex items-center justify-between">
                          <span className="font-medium text-neutral-800">{feat}</span>
                          <span className="text-neutral-600">
                            {stats.calls} calls · {(stats.tokens ?? 0).toLocaleString()} tok · ${(stats.cost_usd ?? 0).toFixed(4)}
                          </span>
                        </div>
                      ))
                    )}
                  </div>
                  <div className="rounded-xl border border-neutral-200 bg-neutral-50 p-3 space-y-2">
                    <p className="font-semibold text-neutral-700">By Model</p>
                    {modelEntries.length === 0 ? (
                      <p className="text-neutral-500">No recorded LLM calls yet.</p>
                    ) : (
                      modelEntries.map(([model, stats]) => (
                        <div key={model} className="flex items-center justify-between">
                          <span className="font-medium text-neutral-800">{model}</span>
                          <span className="text-neutral-600">
                            {stats.calls} calls · {(stats.tokens ?? 0).toLocaleString()} tok · ${(stats.cost_usd ?? 0).toFixed(4)}
                          </span>
                        </div>
                      ))
                    )}
                  </div>
                </div>
                {(usage.top_users ?? []).length > 0 && (
                  <div className="space-y-1.5 text-xs">
                    <p className="font-semibold text-neutral-700">Per-User Token Aggregates (Top 10)</p>
                    {usage.top_users.map((u) => (
                      <div key={u.user_id} className="flex items-center justify-between rounded-lg border border-neutral-200 bg-neutral-50 px-3 py-1.5 text-neutral-700">
                        <span className="font-mono text-[11px]">{u.user_id}</span>
                        <span>{(u.tokens ?? 0).toLocaleString()} tok · ${(u.cost_usd ?? 0).toFixed(4)}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })()}

          <div className="rounded-2xl border border-neutral-200 bg-white">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-neutral-200 px-5 py-4">
              <h3 className="text-base font-semibold text-neutral-900">
                All Users&apos; Runs
              </h3>
              <div className="flex flex-wrap gap-2">
                <input
                  type="text"
                  value={oversightUserFilter}
                  onChange={(e) => setOversightUserFilter(e.target.value)}
                  placeholder="Filter by user ID..."
                  className="rounded-xl border border-neutral-200 bg-neutral-50 px-3 py-1.5 text-xs"
                />
                <select
                  value={oversightStatusFilter}
                  onChange={(e) => setOversightStatusFilter(e.target.value)}
                  className="rounded-xl border border-neutral-200 bg-neutral-50 px-3 py-1.5 text-xs"
                >
                  <option value="">All statuses</option>
                  <option value="succeeded">Succeeded</option>
                  <option value="partial">Partial</option>
                  <option value="awaiting_confirmation">Awaiting confirmation</option>
                  <option value="blocked">Blocked</option>
                  <option value="failed">Failed</option>
                </select>
                <select
                  value={oversightAgentFilter}
                  onChange={(e) => setOversightAgentFilter(e.target.value)}
                  className="rounded-xl border border-neutral-200 bg-neutral-50 px-3 py-1.5 text-xs"
                >
                  <option value="">All agents</option>
                  {agents.map((a) => (
                    <option key={a.name} value={a.name}>
                      {a.display_name}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-neutral-200 bg-neutral-50 text-neutral-500">
                  <tr>
                    <th className="px-5 py-3">User</th>
                    <th className="px-5 py-3">Status</th>
                    <th className="px-5 py-3">Agent</th>
                    <th className="px-5 py-3">Task</th>
                    <th className="px-5 py-3">Time</th>
                    <th className="px-5 py-3 text-right">Duration</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-neutral-100">
                  {(oversightRunsData?.items ?? []).length === 0 ? (
                    <tr>
                      <td colSpan={6} className="py-10 text-center text-neutral-400">
                        No runs found.
                      </td>
                    </tr>
                  ) : (
                    (oversightRunsData?.items ?? []).map((r) => (
                      <tr
                        key={r.id}
                        onClick={() => setOversightRunId(r.id)}
                        className="cursor-pointer hover:bg-neutral-50"
                      >
                        <td className="px-5 py-3 font-medium text-neutral-800">
                          {r.user_name}
                        </td>
                        <td className="px-5 py-3">
                          <RunStatusBadge status={r.status as AgentRun["status"]} />
                        </td>
                        <td className="px-5 py-3 text-neutral-700">{r.agent_name}</td>
                        <td className="max-w-md truncate px-5 py-3 text-neutral-600">
                          {r.task}
                        </td>
                        <td className="px-5 py-3 text-neutral-500">
                          {new Date(r.created_at).toLocaleString()}
                        </td>
                        <td className="px-5 py-3 text-right text-neutral-500">
                          {r.duration_ms != null ? `${r.duration_ms} ms` : "—"}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* Read-Only Admin Oversight Detail Drawer */}
      {isAdmin && oversightRunId && oversightDetail && (
        <div className="fixed inset-y-0 right-0 z-50 flex w-full max-w-lg flex-col border-l border-neutral-200 bg-white shadow-2xl">
          <div className="flex items-center justify-between border-b border-neutral-200 px-5 py-4">
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-base font-semibold text-neutral-900">
                  Oversight Run Detail
                </h3>
                <span className="rounded-full border border-neutral-200 bg-neutral-100 px-2 py-0.5 text-[10px] font-medium text-neutral-700">
                  Read-only
                </span>
              </div>
              <p className="text-xs text-neutral-500">
                {oversightDetail.user_name} ({oversightDetail.user_email}) · {oversightDetail.agent_name}
              </p>
            </div>
            <button
              type="button"
              onClick={() => setOversightRunId(null)}
              className="rounded-lg p-1.5 text-neutral-500 hover:bg-neutral-100"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
          <div className="flex-1 space-y-4 overflow-y-auto p-5 text-xs">
            <div>
              <p className="font-semibold text-neutral-700">Task</p>
              <p className="mt-1 text-neutral-800">{oversightDetail.task}</p>
            </div>
            {oversightDetail.error && (
              <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-red-700">
                {oversightDetail.error}
              </div>
            )}
            {oversightDetail.result_summary && (
              <div className="rounded-xl border border-neutral-200 bg-neutral-50 p-3 text-neutral-700 whitespace-pre-line">
                {oversightDetail.result_summary}
              </div>
            )}
            <div className="space-y-2">
              <p className="font-semibold text-neutral-700">Steps</p>
              {oversightDetail.steps.map((s, idx) => (
                <div key={idx} className="rounded-lg border border-neutral-200 bg-neutral-50 p-2.5">
                  <span className="font-semibold capitalize">{s.step}:</span> {s.detail}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Run Detail Drawer */}
      {drawerRun && (
        <div className="fixed inset-y-0 right-0 z-50 flex w-full max-w-lg flex-col border-l border-neutral-200 bg-white shadow-2xl">
          <div className="flex items-center justify-between border-b border-neutral-200 px-5 py-4">
            <div>
              <h3 className="text-base font-semibold text-neutral-900">
                Run Detail
              </h3>
              <p className="text-xs text-neutral-500">
                {drawerRun.agent_name} · trace {drawerRun.trace_id}
              </p>
            </div>
            <button
              type="button"
              onClick={() => setDrawerRunId(null)}
              className="rounded-lg p-1.5 text-neutral-500 hover:bg-neutral-100"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
          <div className="flex-1 space-y-4 overflow-y-auto p-5 text-xs">
            <div className="flex items-center justify-between">
              <RunStatusBadge status={drawerRun.status} />
              <span className="text-neutral-500">
                {drawerRun.duration_ms != null ? `${drawerRun.duration_ms} ms` : ""}
              </span>
            </div>
            <div className="rounded-xl border border-neutral-200 bg-neutral-50 p-3">
              <p className="font-semibold text-neutral-700">Task</p>
              <p className="mt-1 text-neutral-800">{drawerRun.task}</p>
            </div>
            {drawerRun.error && (
              <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-red-700">
                {drawerRun.error}
              </div>
            )}
            <div>
              <p className="mb-2 font-semibold text-neutral-700">Steps</p>
              <div className="space-y-2">
                {drawerRun.steps.map((s, i) => (
                  <div
                    key={i}
                    className="rounded-lg border border-neutral-200 p-2.5"
                  >
                    <p className="font-medium text-neutral-800">
                      {s.step} {s.tool ? `· ${s.tool}` : ""}
                    </p>
                    <p className="mt-0.5 text-neutral-600">{s.detail}</p>
                  </div>
                ))}
              </div>
            </div>
            {drawerRun.result && (
              <div className="rounded-xl border border-neutral-200 bg-neutral-50 p-3">
                <p className="mb-1 font-semibold text-neutral-700">Result</p>
                <pre className="overflow-x-auto whitespace-pre-wrap text-[11px] text-neutral-700">
                  {JSON.stringify(drawerRun.result, null, 2)}
                </pre>
              </div>
            )}
          </div>
          <div className="flex items-center justify-between border-t border-neutral-200 px-5 py-3.5">
            <div className="flex items-center gap-2">
              {typeof drawerRun.result?.draft_id === "string" && (
                <Link
                  href={`/content/${drawerRun.result.draft_id}`}
                  className="inline-flex items-center gap-1 rounded-lg bg-brand-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-brand-700"
                >
                  Open draft
                  <ExternalLink className="h-3 w-3" />
                </Link>
              )}
              {isAdmin && (
                <a
                  href={`https://cloud.langfuse.com/trace/${drawerRun.trace_id}`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 rounded-lg border border-neutral-200 px-2.5 py-1 text-[11px] font-mono text-neutral-600 hover:border-brand-300 hover:text-brand-700"
                >
                  View trace ({drawerRun.trace_id})
                  <ExternalLink className="h-3 w-3" />
                </a>
              )}
            </div>
            <button
              type="button"
              onClick={() => {
                submitMut.mutate({
                  t: drawerRun.task,
                  a:
                    drawerRun.agent_name === "workflow_coordinator_agent"
                      ? undefined
                      : drawerRun.agent_name,
                });
                setDrawerRunId(null);
              }}
              className="inline-flex items-center gap-1.5 rounded-lg border border-neutral-200 px-3 py-1.5 text-xs font-medium text-neutral-700 hover:bg-neutral-50"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Retry
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
