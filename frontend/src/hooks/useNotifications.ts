"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { notificationsApi } from "@/lib/api-client";
import { useAuth } from "@/lib/auth";
import type { NotificationItem } from "@/types/notification";

export function useNotifications(opts?: {
  unreadOnly?: boolean;
  limit?: number;
  type?: string;
}) {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [tabVisible, setTabVisible] = useState(true);

  useEffect(() => {
    if (typeof document === "undefined") return;
    const onVisibility = () => {
      const visible = document.visibilityState === "visible";
      setTabVisible(visible);
      if (visible && user) {
        queryClient.invalidateQueries({ queryKey: ["notifications-unread"] });
        queryClient.invalidateQueries({ queryKey: ["notifications-list"] });
      }
    };
    const onFocus = () => {
      if (user) {
        queryClient.invalidateQueries({ queryKey: ["notifications-unread"] });
        queryClient.invalidateQueries({ queryKey: ["notifications-list"] });
      }
    };
    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("focus", onFocus);
    return () => {
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("focus", onFocus);
    };
  }, [queryClient, user]);

  const unreadQuery = useQuery({
    queryKey: ["notifications-unread"],
    queryFn: notificationsApi.unreadCount,
    enabled: !!user,
    staleTime: 5_000,
    refetchInterval: user && tabVisible ? 15_000 : false,
  });

  const listQuery = useQuery({
    queryKey: [
      "notifications-list",
      opts?.unreadOnly ?? false,
      opts?.limit ?? 15,
      opts?.type ?? "",
    ],
    queryFn: () =>
      notificationsApi.list({
        unread_only: opts?.unreadOnly || undefined,
        limit: opts?.limit ?? 15,
        type: opts?.type || undefined,
      }),
    enabled: !!user,
    staleTime: 5_000,
  });

  const markReadMut = useMutation({
    mutationFn: (id: string) => notificationsApi.markRead(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications-unread"] });
      queryClient.invalidateQueries({ queryKey: ["notifications-list"] });
    },
  });

  const markAllReadMut = useMutation({
    mutationFn: () => notificationsApi.markAllRead(),
    onSuccess: () => {
      queryClient.setQueryData(["notifications-unread"], { unread_count: 0 });
      queryClient.invalidateQueries({ queryKey: ["notifications-list"] });
    },
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => notificationsApi.remove(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications-unread"] });
      queryClient.invalidateQueries({ queryKey: ["notifications-list"] });
    },
  });

  const unreadCount = unreadQuery.data?.unread_count ?? 0;
  const items: NotificationItem[] = listQuery.data?.items ?? [];

  return {
    unreadCount,
    items,
    nextCursor: listQuery.data?.next_cursor ?? null,
    isLoading: listQuery.isLoading,
    markRead: markReadMut.mutateAsync,
    markAllRead: markAllReadMut.mutateAsync,
    removeNotification: deleteMut.mutateAsync,
    refetch: () => {
      unreadQuery.refetch();
      listQuery.refetch();
    },
  };
}

export function formatRelativeTime(isoDate: string): string {
  const diffSec = Math.max(
    0,
    Math.floor((Date.now() - new Date(isoDate).getTime()) / 1000)
  );
  if (diffSec < 60) return "just now";
  const mins = Math.floor(diffSec / 60);
  if (mins < 60) return `${mins} min ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  if (days < 7) return `${days}d ago`;
  return new Date(isoDate).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
  });
}
