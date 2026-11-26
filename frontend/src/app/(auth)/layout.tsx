import React from "react";
import { AuthSplitLayout } from "@/components/auth/AuthSplitLayout";

export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <AuthSplitLayout>{children}</AuthSplitLayout>;
}
