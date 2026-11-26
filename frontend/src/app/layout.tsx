"use client";

import React, { useState } from "react";
import { Plus_Jakarta_Sans } from "next/font/google";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "@/lib/auth";
import { NetworkWorldBackground } from "@/components/background/NetworkWorldBackground";
import { ChatWidget } from "@/components/chat/ChatWidget";
import { NotificationToastProvider } from "@/components/notifications/NotificationToastProvider";
import "./globals.css";

const jakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  variable: "--font-sans",
  display: "swap",
});

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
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
    <html lang="en" className={jakarta.variable}>
      <body className="font-sans antialiased">
        <QueryClientProvider client={queryClient}>
          <AuthProvider>
            <NotificationToastProvider>
              <NetworkWorldBackground />
              {children}
              <ChatWidget />
            </NotificationToastProvider>
          </AuthProvider>
        </QueryClientProvider>
      </body>
    </html>
  );
}
