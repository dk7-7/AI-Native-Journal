"use client";

import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Shield, UserCheck, UserPlus, UserX } from "lucide-react";
import { adminApi } from "@/lib/api-client";
import { useAuth } from "@/lib/auth";

export default function AdminUsersPage() {
  const { isAdmin } = useAuth();
  const queryClient = useQueryClient();
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("Editor12345!");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { data: users = [], isLoading } = useQuery({
    queryKey: ["admin-users"],
    queryFn: adminApi.listUsers,
    enabled: isAdmin,
  });

  const { data: roleChanges = [] } = useQuery({
    queryKey: ["admin-role-changes"],
    queryFn: adminApi.listRoleChanges,
    enabled: isAdmin,
  });

  const createEditorMut = useMutation({
    mutationFn: () => adminApi.createEditor(email, fullName, password),
    onSuccess: () => {
      setEmail("");
      setFullName("");
      setErrorMsg(null);
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
      queryClient.invalidateQueries({ queryKey: ["admin-role-changes"] });
    },
    onError: (err: unknown) => {
      const msg =
        (err as { response?: { data?: { message?: string } } })?.response?.data
          ?.message || "Failed to create editor";
      setErrorMsg(msg);
    },
  });

  const setRoleMut = useMutation({
    mutationFn: ({ id, role }: { id: string; role: "user" | "editor" }) =>
      adminApi.setRole(id, role),
    onSuccess: () => {
      setErrorMsg(null);
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
      queryClient.invalidateQueries({ queryKey: ["admin-role-changes"] });
    },
  });

  const setActiveMut = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) =>
      adminApi.setActive(id, active),
    onSuccess: () => {
      setErrorMsg(null);
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
  });

  if (!isAdmin) {
    return (
      <div className="max-w-2xl mx-auto rounded-2xl border border-red-200 bg-red-50 p-6 text-sm text-red-700">
        403 Forbidden: Only the system Admin can manage users and roles.
      </div>
    );
  }

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-neutral-900 flex items-center gap-2">
          <Shield className="w-5 h-5 text-brand-600" />
          Users &amp; Role Management
        </h1>
        <p className="text-sm text-neutral-500 mt-0.5">
          Create editors, toggle user &#8644; editor roles, and manage account status.
        </p>
      </div>

      {errorMsg && (
        <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs font-medium">
          {errorMsg}
        </div>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          createEditorMut.mutate();
        }}
        className="bg-white rounded-2xl border border-neutral-200 p-5 space-y-3"
      >
        <div className="text-xs font-semibold uppercase tracking-wider text-neutral-500 flex items-center gap-1.5">
          <UserPlus className="w-4 h-4 text-brand-600" />
          Create or Promote Editor
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
          <input
            type="text"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            placeholder="Full Name"
            required
            className="px-3 py-2 rounded-xl border border-neutral-200 bg-neutral-50 text-sm focus:bg-white focus:outline-none focus:border-brand-600"
          />
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="editor@aicms.dev"
            required
            className="px-3 py-2 rounded-xl border border-neutral-200 bg-neutral-50 text-sm focus:bg-white focus:outline-none focus:border-brand-600"
          />
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Password (8+ chars)"
            required
            className="px-3 py-2 rounded-xl border border-neutral-200 bg-neutral-50 text-sm focus:bg-white focus:outline-none focus:border-brand-600"
          />
          <button
            type="submit"
            disabled={createEditorMut.isPending}
            className="px-4 py-2 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-sm font-medium transition"
          >
            {createEditorMut.isPending ? "Saving..." : "Create / Promote"}
          </button>
        </div>
      </form>

      <div
        tabIndex={0}
        role="region"
        aria-label="Users table"
        className="bg-white rounded-2xl border border-neutral-200 overflow-x-auto overscroll-contain"
      >
        <table className="w-full text-left text-xs">
          <thead className="bg-neutral-50 border-b border-neutral-200 text-neutral-500 font-medium">
            <tr>
              <th className="px-5 py-3.5">User</th>
              <th className="px-5 py-3.5">Role</th>
              <th className="px-5 py-3.5">Status</th>
              <th className="px-5 py-3.5 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100">
            {isLoading ? (
              <tr>
                <td colSpan={4} className="py-10 text-center text-neutral-400">
                  Loading users...
                </td>
              </tr>
            ) : (
              users.map((u) => (
                <tr key={u.id} className="hover:bg-neutral-50/60 transition">
                  <td className="px-5 py-3.5">
                    <div className="font-medium text-sm text-neutral-900">
                      {u.full_name}
                    </div>
                    <div className="text-neutral-400">{u.email}</div>
                  </td>
                  <td className="px-5 py-3.5">
                    <span className="capitalize px-2.5 py-0.5 rounded-full border border-brand-200 bg-brand-50 text-brand-700 font-medium">
                      {u.role}
                    </span>
                  </td>
                  <td className="px-5 py-3.5">
                    {u.is_active ? (
                      <span className="text-emerald-600 font-medium">Active</span>
                    ) : (
                      <span className="text-red-600 font-medium">Deactivated</span>
                    )}
                  </td>
                  <td className="px-5 py-3.5 text-right">
                    {u.role === "admin" ? (
                      <span className="text-neutral-400">Protected Admin</span>
                    ) : (
                      <div className="inline-flex items-center gap-2">
                        <button
                          onClick={() =>
                            setRoleMut.mutate({
                              id: u.id,
                              role: u.role === "user" ? "editor" : "user",
                            })
                          }
                          className="px-3 py-1.5 rounded-lg border border-neutral-200 bg-white hover:bg-neutral-50 text-neutral-700 font-medium transition"
                        >
                          {u.role === "user"
                            ? "Promote to Editor"
                            : "Demote to User"}
                        </button>
                        <button
                          onClick={() =>
                            setActiveMut.mutate({
                              id: u.id,
                              active: !u.is_active,
                            })
                          }
                          className={`px-3 py-1.5 rounded-lg border font-medium inline-flex items-center gap-1 transition ${
                            u.is_active
                              ? "border-red-200 bg-red-50 text-red-600 hover:bg-red-100"
                              : "border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                          }`}
                        >
                          {u.is_active ? (
                            <>
                              <UserX className="w-3.5 h-3.5" /> Deactivate
                            </>
                          ) : (
                            <>
                              <UserCheck className="w-3.5 h-3.5" /> Activate
                            </>
                          )}
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {roleChanges.length > 0 && (
        <div className="bg-white rounded-2xl border border-neutral-200 p-5 space-y-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-neutral-400">
            Role Change Audit Log
          </h2>
          <div className="divide-y divide-neutral-100 text-xs">
            {roleChanges.map((rc) => (
              <div key={rc.id} className="py-2.5 flex justify-between text-neutral-600">
                <span>
                  User {rc.target_user_id.slice(0, 8)}...: {rc.old_role} &rarr;{" "}
                  <strong className="text-neutral-900">{rc.new_role}</strong>
                </span>
                <span className="text-neutral-400">
                  {new Date(rc.created_at).toLocaleString()}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
