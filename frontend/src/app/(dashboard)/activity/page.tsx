"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { activityApi } from "@/lib/api-client";
import { useAuth } from "@/lib/auth";

export default function ActivityPage() {
  const { isReviewer, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && !isReviewer) {
      router.replace("/dashboard");
    }
  }, [loading, isReviewer, router]);

  const { data: logs = [], isLoading, refetch, isFetching } = useQuery({
    queryKey: ["activity-log"],
    queryFn: () => activityApi.list({ limit: 100 }),
    enabled: isReviewer,
    refetchInterval: 5000,
  });

  if (loading || !isReviewer) {
    return null;
  }

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-neutral-900">
            Activity Log
          </h1>
          <p className="text-sm text-neutral-500 mt-0.5">
            Audit trail of logins, drafts, approvals, and publishing.
          </p>
        </div>
        <button
          onClick={() => refetch()}
          className="px-3.5 py-2 rounded-xl border border-neutral-200 bg-white hover:bg-brand-50 text-neutral-700 text-xs font-medium flex items-center gap-2 transition"
        >
          <RefreshCw className={`w-3.5 h-3.5 text-brand-600 ${isFetching ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      <div
        tabIndex={0}
        role="region"
        aria-label="Activity log table"
        className="bg-white rounded-2xl border border-neutral-200 overflow-x-auto overscroll-contain"
      >
        <table className="w-full text-left text-xs">
          <thead className="bg-neutral-50 border-b border-neutral-200 text-neutral-500 font-medium">
            <tr>
              <th className="px-5 py-3.5">Timestamp</th>
              <th className="px-5 py-3.5">Actor</th>
              <th className="px-5 py-3.5">Action</th>
              <th className="px-5 py-3.5">Entity</th>
              <th className="px-5 py-3.5">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100">
            {isLoading ? (
              <tr>
                <td colSpan={5} className="py-12 text-center text-neutral-400">
                  Loading...
                </td>
              </tr>
            ) : (
              logs.map((log) => (
                <tr key={log.id} className="hover:bg-neutral-50/60 transition">
                  <td className="px-5 py-3.5 text-neutral-500 whitespace-nowrap">
                    {new Date(log.created_at).toLocaleString()}
                  </td>
                  <td className="px-5 py-3.5">
                    <span className="px-2 py-0.5 rounded-full bg-brand-50 text-brand-700 capitalize font-medium">
                      {log.actor_type}
                    </span>
                  </td>
                  <td className="px-5 py-3.5 font-medium text-neutral-900">
                    {log.action}
                  </td>
                  <td className="px-5 py-3.5 text-neutral-500">
                    {log.entity_type || "-"}
                  </td>
                  <td className="px-5 py-3.5 text-neutral-500 max-w-xs truncate">
                    {log.details_json ? JSON.stringify(log.details_json) : "-"}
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
