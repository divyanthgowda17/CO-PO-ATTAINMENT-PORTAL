import { Pencil, Plus } from "lucide-react";
import { useState } from "react";
import { api, apiError, type ApiErrorInfo } from "@/api/client";
import type { Department, Role, User } from "@/api/types";
import { useAuth } from "@/auth/AuthContext";
import { Badge, Button, Card, ErrorList, PageHeader, SelectInput, Spinner, TextInput, fmt } from "@/components/ui";
import { DataTable } from "@/components/ui/DataTable";
import { Modal } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import { useApi } from "@/lib/useApi";

export function UsersPage() {
  const users = useApi<User[]>("/users");
  const depts = useApi<Department[]>("/departments");
  const [edit, setEdit] = useState<User | "new" | null>(null);
  return (
    <div>
      <PageHeader title="Users" subtitle="Administrators, faculty and department coordinators. You can change a sign-in address or reset a password here."
        actions={<Button icon={<Plus className="h-4 w-4" />} onClick={() => setEdit("new")}>New user</Button>} />
      <Card>
        {users.loading ? <Spinner /> : (
          <DataTable rows={users.data ?? []} rowKey={(u) => u.id} columns={[
            { key: "full_name", header: "Name", render: (u) => <span className="font-medium">{u.full_name}</span> },
            { key: "email", header: "Email" },
            { key: "role", header: "Role", render: (u) => <Badge tone={u.role === "admin" ? "violet" : u.role === "faculty" ? "blue" : "green"}>{u.role}</Badge> },
            { key: "department", header: "Department", value: (u) => depts.data?.find((d) => d.id === u.department_id)?.code ?? "—" },
            { key: "is_active", header: "Status", render: (u) => <Badge tone={u.is_active ? "green" : "gray"}>{u.is_active ? "active" : "disabled"}</Badge> },
            { key: "last_login_at", header: "Last login", render: (u) => fmt.date(u.last_login_at) },
            { key: "e", header: "", sortable: false, render: (u) => <Button size="sm" variant="ghost" aria-label={`Edit ${u.email}`} icon={<Pencil className="h-3.5 w-3.5" />} onClick={() => setEdit(u)} /> },
          ]} />
        )}
      </Card>
      {edit && <UserDialog user={edit === "new" ? null : edit} depts={depts.data ?? []} onClose={() => setEdit(null)} onSaved={users.reload} />}
    </div>
  );
}

function UserDialog({ user, depts, onClose, onSaved }: { user: User | null; depts: Department[]; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const { user: me } = useAuth();
  const [f, setF] = useState({ email: user?.email ?? "", full_name: user?.full_name ?? "", role: (user?.role ?? "faculty") as Role,
    department_id: String(user?.department_id ?? ""), password: "", is_active: user?.is_active ?? true });
  const [err, setErr] = useState<ApiErrorInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const pwErr = f.password && f.password.length < 8 ? "At least 8 characters" : null;
  const deptErr = f.role === "coordinator" && !f.department_id ? "Coordinators need a department" : null;
  const self = user?.id === me?.id;
  const save = async () => {
    setBusy(true); setErr(null);
    const dep = f.department_id ? Number(f.department_id) : null;
    try {
      if (user) await api.patch(`/users/${user.id}`, { ...(f.email !== user.email ? { email: f.email } : {}), full_name: f.full_name, role: f.role, department_id: dep, is_active: f.is_active, ...(f.password ? { password: f.password } : {}) });
      else await api.post("/users", { email: f.email, full_name: f.full_name, role: f.role, department_id: dep, password: f.password });
      toast.success(user ? "User updated" : "User created"); onSaved(); onClose();
    } catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  return (
    <Modal open onClose={onClose} title={user ? `Edit ${user.email}` : "New user"} footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button>
      <Button loading={busy} disabled={!!pwErr || !!deptErr || f.full_name.length < 2 || (!user && (!f.email || !f.password))} onClick={save}>Save</Button></>}>
      {err && <div className="mb-3"><ErrorList message={err.message} errors={err.errors} /></div>}
      <div className="grid gap-3 sm:grid-cols-2">
        <TextInput label="Email" type="email" value={f.email} hint={user ? "This is the sign-in address" : undefined} onChange={(e) => setF({ ...f, email: e.target.value })} />
        <TextInput label="Full name" value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} />
        <SelectInput label="Role" value={f.role} disabled={self} onChange={(e) => setF({ ...f, role: e.target.value as Role })}>
          <option value="faculty">Faculty</option><option value="coordinator">Department coordinator</option><option value="admin">Administrator</option></SelectInput>
        <SelectInput label="Department" value={f.department_id} error={deptErr} onChange={(e) => setF({ ...f, department_id: e.target.value })}>
          <option value="">—</option>{depts.map((d) => <option key={d.id} value={d.id}>{d.code}</option>)}</SelectInput>
        <TextInput label={user ? "Reset password (optional)" : "Initial password"} type="password" autoComplete="new-password" value={f.password} error={pwErr} onChange={(e) => setF({ ...f, password: e.target.value })} />
        {user && <label className="mt-6 flex items-center gap-2 text-sm"><input type="checkbox" disabled={self} checked={f.is_active} onChange={(e) => setF({ ...f, is_active: e.target.checked })} /> Account active</label>}
      </div>
    </Modal>
  );
}
