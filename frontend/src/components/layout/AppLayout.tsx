import {
  BarChart3, BookOpen, ClipboardList, FileSpreadsheet, GraduationCap, History, KeyRound, LayoutDashboard, LogOut, Menu,
  Settings2, ShieldCheck, SlidersHorizontal, Users, X,
} from "lucide-react";
import type { ReactNode } from "react";
import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { api } from "@/api/client";
import type { Role } from "@/api/types";
import { useAuth } from "@/auth/AuthContext";
import { Badge, Button, TextInput, cx } from "@/components/ui";
import { Modal } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";

interface NavItem { to: string; label: string; icon: ReactNode; roles?: Role[] }
const NAV: { section?: string; items: NavItem[] }[] = [
  { items: [
    { to: "/", label: "Dashboard", icon: <LayoutDashboard className="h-4 w-4" /> },
    { to: "/courses", label: "Courses", icon: <BookOpen className="h-4 w-4" /> },
    { to: "/reports", label: "Reports", icon: <FileSpreadsheet className="h-4 w-4" /> },
    { to: "/students", label: "Students", icon: <GraduationCap className="h-4 w-4" />, roles: ["admin", "coordinator"] },
  ] },
  { section: "Administration", items: [
    { to: "/admin/setup", label: "Academic setup", icon: <Settings2 className="h-4 w-4" />, roles: ["admin"] },
    { to: "/admin/catalog", label: "Course catalog", icon: <ClipboardList className="h-4 w-4" />, roles: ["admin"] },
    { to: "/admin/users", label: "Users", icon: <Users className="h-4 w-4" />, roles: ["admin"] },
    { to: "/admin/rules", label: "Calculation rules", icon: <SlidersHorizontal className="h-4 w-4" />, roles: ["admin", "coordinator"] },
    { to: "/admin/imports", label: "Import history", icon: <History className="h-4 w-4" />, roles: ["admin"] },
    { to: "/admin/audit", label: "Audit log", icon: <ShieldCheck className="h-4 w-4" />, roles: ["admin"] },
  ] },
];

const ROLE_LABEL: Record<Role, string> = { admin: "Administrator", faculty: "Faculty", coordinator: "Dept. Coordinator" };

export function AppLayout() {
  const { user, logout } = useAuth();
  const nav = useNavigate();
  const [open, setOpen] = useState(false);
  const [pwOpen, setPwOpen] = useState(false);
  if (!user) return null;

  const sidebar = (
    <nav className="flex h-full flex-col" aria-label="Main navigation">
      <div className="flex items-center gap-2 px-4 py-4">
        <div className="flex h-8 w-8 items-center justify-center rounded-md bg-white/10"><BarChart3 className="h-4 w-4 text-white" /></div>
        <div>
          <p className="text-sm font-semibold leading-tight text-white">CO–PO Attainment</p>
          <p className="text-[11px] leading-tight text-navy-200">Standardisation portal</p>
        </div>
      </div>
      <div className="flex-1 space-y-5 overflow-y-auto px-2 py-2">
        {NAV.map((group, gi) => {
          const items = group.items.filter((i) => !i.roles || i.roles.includes(user.role));
          if (!items.length) return null;
          return (
            <div key={gi}>
              {group.section && <p className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-navy-300">{group.section}</p>}
              {items.map((i) => (
                <NavLink key={i.to} to={i.to} end={i.to === "/"} onClick={() => setOpen(false)}
                  className={({ isActive }) => cx("flex items-center gap-2.5 rounded-md px-3 py-2 text-sm transition-colors",
                    isActive ? "bg-white/10 font-medium text-white" : "text-navy-100 hover:bg-white/5 hover:text-white")}>
                  {i.icon}{i.label}
                </NavLink>
              ))}
            </div>
          );
        })}
      </div>
      <div className="border-t border-white/10 p-3 text-[11px] text-navy-300">Synthetic demo data is labelled “demo”. Calculation rules need faculty approval before official use.</div>
    </nav>
  );

  return (
    <div className="min-h-screen lg:pl-60">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-60 bg-navy-900 lg:block">{sidebar}</aside>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-slate-900/50" onClick={() => setOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-64 bg-navy-900">{sidebar}</aside>
        </div>
      )}
      <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-slate-200 bg-white/95 px-4 backdrop-blur">
        <button type="button" className="rounded p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden" onClick={() => setOpen(!open)} aria-label="Toggle navigation">
          {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
        <div className="hidden text-sm text-slate-500 lg:block">Outcome-based education · CO &amp; PO attainment</div>
        <div className="flex items-center gap-3">
          <div className="text-right">
            <p className="text-sm font-medium leading-tight text-slate-800">{user.full_name}</p>
            <p className="text-xs leading-tight text-slate-500">{user.email}</p>
          </div>
          <Badge tone={user.role === "admin" ? "violet" : user.role === "faculty" ? "blue" : "green"}>{ROLE_LABEL[user.role]}</Badge>
          <Button variant="ghost" size="sm" onClick={() => setPwOpen(true)} aria-label="Change password" icon={<KeyRound className="h-4 w-4" />} />
          <Button variant="ghost" size="sm" onClick={() => { logout(); nav("/login"); }} icon={<LogOut className="h-4 w-4" />}>Sign out</Button>
        </div>
      </header>
      <main className="mx-auto max-w-[1400px] p-4 lg:p-6"><Outlet /></main>
      <ChangePassword open={pwOpen} onClose={() => setPwOpen(false)} />
    </div>
  );
}

function ChangePassword({ open, onClose }: { open: boolean; onClose: () => void }) {
  const toast = useToast();
  const [cur, setCur] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const err = next && next.length < 8 ? "At least 8 characters" : confirm && confirm !== next ? "Passwords do not match" : null;
  const submit = async () => {
    setBusy(true);
    try {
      await api.post("/auth/change-password", { current_password: cur, new_password: next });
      toast.success("Password changed");
      setCur(""); setNext(""); setConfirm("");
      onClose();
    } catch (e) { toast.fromError(e); } finally { setBusy(false); }
  };
  return (
    <Modal open={open} onClose={onClose} title="Change password" size="sm" footer={<>
      <Button variant="secondary" onClick={onClose}>Cancel</Button>
      <Button onClick={submit} loading={busy} disabled={!cur || !next || !!err || next !== confirm}>Update password</Button>
    </>}>
      <div className="space-y-3">
        <TextInput label="Current password" type="password" value={cur} onChange={(e) => setCur(e.target.value)} autoComplete="current-password" />
        <TextInput label="New password" type="password" value={next} onChange={(e) => setNext(e.target.value)} autoComplete="new-password" />
        <TextInput label="Confirm new password" type="password" value={confirm} onChange={(e) => setConfirm(e.target.value)} error={err} autoComplete="new-password" />
      </div>
    </Modal>
  );
}
