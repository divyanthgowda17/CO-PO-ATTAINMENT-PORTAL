import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import type { Role } from "@/api/types";
import { Spinner } from "@/components/ui";
import { useAuth } from "./AuthContext";

/** Client-side guard for navigation only; the API enforces every permission itself. */
export function RequireAuth({ children, roles }: { children: ReactNode; roles?: Role[] }) {
  const { user, ready } = useAuth();
  const loc = useLocation();
  if (!ready) return <Spinner label="Checking session…" />;
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname }} />;
  if (roles && !roles.includes(user.role)) {
    return (
      <div className="mx-auto mt-16 max-w-md rounded-lg border border-slate-200 bg-white p-6 text-center shadow-card">
        <h1 className="text-lg font-semibold text-slate-800">Access restricted</h1>
        <p className="mt-1 text-sm text-slate-500">Your role ({user.role}) does not have access to this page.</p>
      </div>
    );
  }
  return <>{children}</>;
}
