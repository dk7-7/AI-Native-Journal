"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, X } from "lucide-react";
import { approvalApi } from "@/lib/api-client";
import { useAuth } from "@/lib/auth";

export default function ApprovalsPage() {
  const [statusFilter, setStatusFilter] = useState<
    "pending" | "approved" | "rejected"
  >("pending");
  const [notes, setNotes] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const { isReviewer } = useAuth();
  const queryClient = useQueryClient();

  const { data: approvals = [], isLoading } = useQuery({
    queryKey: ["approvals", statusFilter],
    queryFn: () => approvalApi.list(statusFilter),
    refetchInterval: 4000,
  });

  const approveMut = useMutation({
    mutationFn: (id: string) => approvalApi.approve(id, notes || undefined),
    onSuccess: () => {
      setNotes("");
      setErrorMsg(null);
      queryClient.invalidateQueries({ queryKey: ["approvals"] });
      queryClient.invalidateQueries({ queryKey: ["pending-approvals"] });
      queryClient.invalidateQueries({ queryKey: ["content-list"] });
    },
    onError: (err: unknown) => {
      const msg =
        (err as { response?: { data?: { message?: string } } })?.response?.data
          ?.message || "Approval failed";
      setErrorMsg(msg);
    },
  });

  const rejectMut = useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) =>
      approvalApi.reject(id, reason),
    onSuccess: () => {
      setNotes("");
      setErrorMsg(null);
      queryClient.invalidateQueries({ queryKey: ["approvals"] });
      queryClient.invalidateQueries({ queryKey: ["pending-approvals"] });
      queryClient.invalidateQueries({ queryKey: ["content-list"] });
    },
    onError: (err: unknown) => {
      const msg =
        (err as { response?: { data?: { message?: string } } })?.response?.data
          ?.message || "Rejection failed (a reason is required)";
      setErrorMsg(msg);
    },
  });

  const handleReject = (id: string) => {
    if (notes.trim().length < 3) {
      setErrorMsg(
        "Please enter a rejection reason (at least 3 characters) before rejecting."
      );
      return;
    }
    rejectMut.mutate({ id, reason: notes.trim() });
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-neutral-900">
            Review Queue
          </h1>
          <p className="text-sm text-neutral-500 mt-0.5">
            Approve or reject submitted drafts. Authors publish their own approved articles.
          </p>
        </div>

        <div className="flex gap-1 rounded-xl border border-neutral-200 p-1 bg-white">
          {(["pending", "approved", "rejected"] as const).map((st) => (
            <button
              key={st}
              onClick={() => setStatusFilter(st)}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-medium capitalize transition ${
                statusFilter === st
                  ? "bg-brand-600 text-white"
                  : "text-neutral-600 hover:bg-neutral-50"
              }`}
            >
              {st}
            </button>
          ))}
        </div>
      </div>

      {errorMsg && (
        <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs font-medium">
          {errorMsg}
        </div>
      )}

      {isReviewer && statusFilter === "pending" && (
        <div className="bg-white rounded-2xl border border-neutral-200 p-5">
          <label className="block text-xs font-medium text-neutral-600 mb-1.5">
            Review Notes / Rejection Reason (required for Reject)
          </label>
          <input
            type="text"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Enter approval notes or required rejection reason..."
            className="w-full px-3.5 py-2 rounded-xl border border-neutral-200 bg-neutral-50 text-sm focus:bg-white focus:outline-none focus:border-brand-600 transition"
          />
        </div>
      )}

      <div className="space-y-3">
        {isLoading ? (
          <p className="text-xs text-neutral-400">Loading approvals...</p>
        ) : approvals.length === 0 ? (
          <div className="bg-white rounded-2xl border border-neutral-200 p-12 text-center text-xs text-neutral-400">
            No {statusFilter} approvals.
          </div>
        ) : (
          approvals.map((a) => (
            <div
              key={a.id}
              className="bg-white rounded-2xl border border-neutral-200 p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
            >
              <div>
                <div className="font-semibold text-neutral-900">
                  {a.content_title || `Content ${a.content_id}`}
                </div>
                <div className="text-xs text-neutral-500 mt-1">
                  Status: <span className="capitalize">{a.status}</span> &bull;
                  Version v{a.content_version || 1} &bull; Article:{" "}
                  <span className="capitalize">
                    {a.content_status?.replace("_", " ") || "unknown"}
                  </span>
                </div>
                {a.reviewer_notes && (
                  <p className="text-xs text-neutral-600 mt-1.5">
                    Note: &ldquo;{a.reviewer_notes}&rdquo;
                  </p>
                )}
              </div>

              <div className="flex items-center gap-2">
                {isReviewer && a.status === "pending" && (
                  <>
                    <button
                      onClick={() => approveMut.mutate(a.id)}
                      className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium flex items-center gap-1.5 transition"
                    >
                      <Check className="w-3.5 h-3.5" /> Approve
                    </button>
                    <button
                      onClick={() => handleReject(a.id)}
                      className="px-4 py-2 rounded-xl bg-white hover:bg-red-50 text-red-600 border border-red-200 text-xs font-medium flex items-center gap-1.5 transition"
                    >
                      <X className="w-3.5 h-3.5" /> Reject
                    </button>
                  </>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
