"use client";

import React, { useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "@/lib/auth";
import { NetworkWorldBackground } from "@/components/background/NetworkWorldBackground";
import { ChatWidget } from "@/components/chat/ChatWidget";
import { NotificationToastProvider } from "@/components/notifications/NotificationToastProvider";

export function AppProviders({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 30_000,
            gcTime: 5 * 60_000,
            refetchOnWindowFocus: false,
            retry: 1,
          },
        },
      })
  );

  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <NotificationToastProvider>
          <NetworkWorldBackground />
          {children}
          <ChatWidget />
        </NotificationToastProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}
