"use client";

import React, { createContext, useContext, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { authApi } from "@/lib/api-client";
import type { User, UserRole } from "@/types";

interface AuthContextValue {
  user: User | null;
  role: UserRole | null;
  loading: boolean;
  isAdmin: boolean;
  isEditor: boolean;
  isUser: boolean;
  canCreate: boolean;
  canEdit: boolean;
  isReviewer: boolean;
  isLoggingOut: React.MutableRefObject<boolean>;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const isLoggingOut = useRef(false);
  const previousAgentScope = useRef<string | null>(null);
  const router = useRouter();
  const queryClient = useQueryClient();

  useEffect(() => {
    const token =
      typeof window !== "undefined" ? localStorage.getItem("aicms_token") : null;
    if (!token) {
      setLoading(false);
      return;
    }
    authApi
      .me()
      .then((u) => setUser(u))
      .catch(() => {
        localStorage.removeItem("aicms_token");
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    const scope = user ? `${user.id}:${user.role}` : null;
    if (previousAgentScope.current !== scope) {
      queryClient.removeQueries({
        predicate: (query) =>
          typeof query.queryKey[0] === "string" &&
          (query.queryKey[0].startsWith("agent-") ||
            query.queryKey[0].startsWith("agents-") ||
            query.queryKey[0].startsWith("admin-agent") ||
            query.queryKey[0].startsWith("admin-assistant-")),
      });
      previousAgentScope.current = scope;
    }
  }, [queryClient, user?.id, user?.role]);

  const login = async (email: string, password: string) => {
    isLoggingOut.current = false;
    queryClient.clear();
    const res = await authApi.login(email, password);
    localStorage.setItem("aicms_token", res.access_token);
    setUser(res.user);
  };

  const logout = () => {
    isLoggingOut.current = true;
    localStorage.removeItem("aicms_token");
    sessionStorage.removeItem("ainative_intro_seen");
    queryClient.clear();
    setUser(null);
    router.replace("/");
    setTimeout(() => {
      isLoggingOut.current = false;
    }, 500);
  };

  const role = user?.role ?? null;
  const isAdmin = role === "admin";
  const isEditor = role === "editor";
  const isUser = role === "user";
  const canCreate = isUser;
  const canEdit = isUser;
  const isReviewer = isEditor || isAdmin;

  return (
    <AuthContext.Provider
      value={{
        user,
        role,
        loading,
        isAdmin,
        isEditor,
        isUser,
        canCreate,
        canEdit,
        isReviewer,
        isLoggingOut,
        login,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}
