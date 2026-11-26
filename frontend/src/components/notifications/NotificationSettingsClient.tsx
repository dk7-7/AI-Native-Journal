"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Check } from "lucide-react";
import { notificationsApi } from "@/lib/api-client";
import type {
  NotificationPreferencesResponse,
  NotificationPreferencesUpdate,
} from "@/types/notification";

export default function NotificationSettingsClient() {
  const queryClient = useQueryClient();
  const [savedNotice, setSavedNotice] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["notification-preferences"],
    queryFn: notificationsApi.getPreferences,
  });

  const updateMut = useMutation({
    mutationFn: (payload: NotificationPreferencesUpdate) =>
      notificationsApi.updatePreferences(payload),
    onMutate: async (payload) => {
      await queryClient.cancelQueries({
        queryKey: ["notification-preferences"],
      });
      const prev = queryClient.getQueryData<NotificationPreferencesResponse>([
        "notification-preferences",
      ]);
      if (prev) {
        queryClient.setQueryData<NotificationPreferencesResponse>(
          ["notification-preferences"],
          {
            ...prev,
            email_digest: payload.email_digest,
            items: prev.items.map((row) => {
              const updated = payload.items.find(
                (i) => i.category === row.category
              );
              return updated ? { ...row, ...updated } : row;
            }),
          }
        );
      }
      return { prev };
    },
    onError: (_err, _vars, ctx) => {
      if (ctx?.prev) {
        queryClient.setQueryData(["notification-preferences"], ctx.prev);
      }
    },
    onSuccess: (next) => {
      queryClient.setQueryData(["notification-preferences"], next);
      setSavedNotice(true);
      setTimeout(() => setSavedNotice(false), 2000);
    },
  });

  const handleToggle = (
    category: "review" | "publishing" | "account" | "documents",
    field: "in_app" | "email",
    nextVal: boolean
  ) => {
    if (!data) return;
    updateMut.mutate({
      email_digest: data.email_digest,
      quiet_hours_start: data.quiet_hours_start,
      quiet_hours_end: data.quiet_hours_end,
      items: data.items.map((item) => ({
        category: item.category,
        in_app:
          item.category === category && field === "in_app"
            ? nextVal
            : item.in_app,
        email:
          item.category === category && field === "email"
            ? nextVal
            : item.email,
      })),
    });
  };

  const handleDigestChange = (digest: "off" | "daily" | "weekly") => {
    if (!data) return;
    updateMut.mutate({
      email_digest: digest,
      quiet_hours_start: data.quiet_hours_start,
      quiet_hours_end: data.quiet_hours_end,
      items: data.items.map((item) => ({
        category: item.category,
        in_app: item.in_app,
        email: item.email,
      })),
    });
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <Link
            href="/notifications"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-brand-600 hover:text-brand-700"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Notifications
          </Link>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-neutral-900">
            Notification Preferences
          </h1>
          <p className="mt-0.5 text-sm text-neutral-500">
            Choose which events appear in-app or trigger email alerts.
          </p>
        </div>

        {savedNotice && (
          <span
            role="status"
            className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-700"
          >
            <Check className="h-3.5 w-3.5" />
            Saved
          </span>
        )}
      </div>

      <div className="overflow-hidden rounded-2xl border border-neutral-200 bg-white shadow-xs">
        {isLoading || !data ? (
          <div className="p-8 text-center text-xs text-neutral-400">
            Loading preferences...
          </div>
        ) : (
          <>
            <table className="w-full text-left text-sm">
              <thead className="border-b border-neutral-100 bg-neutral-50/70 text-xs uppercase text-neutral-500">
                <tr>
                  <th className="px-5 py-3.5 font-medium">Category</th>
                  <th className="px-5 py-3.5 text-center font-medium">
                    In-app
                  </th>
                  <th className="px-5 py-3.5 text-center font-medium">Email</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-100">
                {data.items.map((item) => (
                  <tr key={item.category}>
                    <td className="px-5 py-4">
                      <div className="font-medium text-neutral-900">
                        {item.label}
                      </div>
                      <div className="mt-0.5 text-xs text-neutral-500">
                        {item.description}
                      </div>
                    </td>
                    <td className="px-5 py-4 text-center">
                      <input
                        type="checkbox"
                        aria-label={`${item.label} in-app notifications`}
                        checked={item.in_app}
                        onChange={(e) =>
                          handleToggle(
                            item.category,
                            "in_app",
                            e.target.checked
                          )
                        }
                        className="h-4 w-4 accent-brand-600 cursor-pointer"
                      />
                    </td>
                    <td className="px-5 py-4 text-center">
                      <input
                        type="checkbox"
                        aria-label={`${item.label} email notifications`}
                        checked={item.email}
                        onChange={(e) =>
                          handleToggle(item.category, "email", e.target.checked)
                        }
                        className="h-4 w-4 accent-brand-600 cursor-pointer"
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>

            <div className="flex flex-col gap-3 border-t border-neutral-100 bg-neutral-50/50 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <div className="text-sm font-medium text-neutral-900">
                  Email digest
                </div>
                <p className="text-xs text-neutral-500">
                  Receive a summary of missed notifications on a schedule.
                </p>
              </div>
              <select
                aria-label="Email digest frequency"
                value={data.email_digest}
                onChange={(e) =>
                  handleDigestChange(
                    e.target.value as "off" | "daily" | "weekly"
                  )
                }
                className="h-10 rounded-xl border border-neutral-200 bg-white px-3 text-xs font-medium text-neutral-700 focus:border-brand-600 focus:outline-none"
              >
                <option value="off">Off</option>
                <option value="daily">Daily</option>
                <option value="weekly">Weekly</option>
              </select>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
