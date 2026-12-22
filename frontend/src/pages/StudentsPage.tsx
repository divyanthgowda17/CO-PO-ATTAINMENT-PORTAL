import { ChevronLeft, ChevronRight, Pencil, Plus, Search, Upload } from "lucide-react";
import { useEffect, useState } from "react";
import { api, apiError, type ApiErrorInfo } from "@/api/client";
import type { AcademicYear, Paged, Program, Student } from "@/api/types";
import { useAuth } from "@/auth/AuthContext";
import { ImportWizard } from "@/components/ImportWizard";
import { Alert, Badge, Button, Card, ErrorList, PageHeader, SelectInput, Spinner, TextInput } from "@/components/ui";
import { Modal } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import { useApi } from "@/lib/useApi";

export function StudentsPage() {
  const { hasRole } = useAuth();
  const isAdmin = hasRole("admin");
  const [search, setSearch] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [programId, setProgramId] = useState("");
  const programs = useApi<Program[]>("/programs");
  const years = useApi<AcademicYear[]>("/academic-years");
  const params = new URLSearchParams({ page: String(page), page_size: "50", ...(q ? { search: q } : {}), ...(programId ? { program_id: programId } : {}) });
  const list = useApi<Paged<Student>>(`/students?${params}`);
  const [edit, setEdit] = useState<Student | "new" | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [imp, setImp] = useState({ program_id: "", academic_year_id: "", update_existing: false });
  useEffect(() => { const t = setTimeout(() => { setQ(search); setPage(1); }, 300); return () => clearTimeout(t); }, [search]);
  const pages = list.data ? Math.max(1, Math.ceil(list.data.total / list.data.page_size)) : 1;

  return (
    <div>
      <PageHeader title="Students" subtitle="Student master list. USN is the matching key for all imports."
        actions={isAdmin && <>
          <Button variant="secondary" icon={<Upload className="h-4 w-4" />} onClick={() => setImportOpen(true)}>Import roster</Button>
          <Button icon={<Plus className="h-4 w-4" />} onClick={() => setEdit("new")}>Add student</Button>
        </>} />
      <Card>
        <div className="mb-3 flex flex-wrap gap-2">
          <div className="relative w-full max-w-xs">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
            <input aria-label="Search students" className="input pl-8" placeholder="Search USN or name…" value={search} onChange={(e) => setSearch(e.target.value)} />
          </div>
          <select aria-label="Filter by program" className="input w-48" value={programId} onChange={(e) => { setProgramId(e.target.value); setPage(1); }}>
            <option value="">All programs</option>{(programs.data ?? []).map((p) => <option key={p.id} value={p.id}>{p.code}</option>)}
          </select>
        </div>
        {list.error && <Alert tone="error">{list.error.message}</Alert>}
        {list.loading && !list.data ? <Spinner /> : (
          <>
            <div className="overflow-x-auto rounded-md border border-slate-200">
              <table className="table-base">
                <thead><tr><th className="th">USN</th><th className="th">Name</th><th className="th">Program</th><th className="th">Batch</th><th className="th">Sem</th><th className="th">Section</th><th className="th">Status</th>{isAdmin && <th className="th" />}</tr></thead>
                <tbody className="divide-y divide-slate-100">
                  {(list.data?.items ?? []).map((s) => (
                    <tr key={s.id}>
                      <td className="td font-mono text-xs">{s.usn}</td><td className="td">{s.full_name}</td>
                      <td className="td">{programs.data?.find((p) => p.id === s.program_id)?.code ?? "—"}</td>
                      <td className="td">{s.batch_year ?? "—"}</td><td className="td">{s.current_semester ?? "—"}</td><td className="td">{s.section ?? "—"}</td>
                      <td className="td"><Badge tone={s.is_active ? "green" : "gray"}>{s.is_active ? "active" : "inactive"}</Badge></td>
                      {isAdmin && <td className="td text-right"><Button size="sm" variant="ghost" aria-label={`Edit ${s.usn}`} icon={<Pencil className="h-3.5 w-3.5" />} onClick={() => setEdit(s)} /></td>}
                    </tr>
                  ))}
                  {!list.data?.items.length && <tr><td colSpan={8} className="td py-8 text-center text-slate-500">No students found.</td></tr>}
                </tbody>
              </table>
            </div>
            <div className="mt-2 flex items-center justify-between text-xs text-slate-500">
              <span>{list.data?.total ?? 0} students</span>
              <div className="flex items-center gap-1">
                <Button size="sm" variant="secondary" aria-label="Previous page" disabled={page <= 1} onClick={() => setPage(page - 1)} icon={<ChevronLeft className="h-3.5 w-3.5" />} />
                <span className="px-2">Page {page} / {pages}</span>
                <Button size="sm" variant="secondary" aria-label="Next page" disabled={page >= pages} onClick={() => setPage(page + 1)} icon={<ChevronRight className="h-3.5 w-3.5" />} />
              </div>
            </div>
          </>
        )}
      </Card>
      {edit && <StudentDialog s={edit === "new" ? null : edit} programs={programs.data ?? []} years={years.data ?? []} onClose={() => setEdit(null)} onSaved={list.reload} />}
      <ImportWizard open={importOpen} onClose={() => setImportOpen(false)} kind="students" title="Import student roster"
        options={{ program_id: Number(imp.program_id) || undefined, academic_year_id: Number(imp.academic_year_id) || undefined, update_existing: imp.update_existing }}
        optionsValid={!!imp.program_id}
        optionsForm={<div className="grid gap-3 sm:grid-cols-3">
          <SelectInput label="Program (required)" value={imp.program_id} onChange={(e) => setImp({ ...imp, program_id: e.target.value })}>
            <option value="">Select…</option>{(programs.data ?? []).map((p) => <option key={p.id} value={p.id}>{p.code} — {p.name}</option>)}
          </SelectInput>
          <SelectInput label="Academic year" value={imp.academic_year_id} onChange={(e) => setImp({ ...imp, academic_year_id: e.target.value })}>
            <option value="">—</option>{(years.data ?? []).map((y) => <option key={y.id} value={y.id}>{y.label}</option>)}
          </SelectInput>
          <label className="mt-6 flex items-center gap-2 text-sm"><input type="checkbox" checked={imp.update_existing} onChange={(e) => setImp({ ...imp, update_existing: e.target.checked })} /> Update existing USNs</label>
        </div>}
        help={<>Columns: <b>USN</b>, <b>Name</b> (required); optional Batch, Semester, Section, Email. Duplicate and malformed USNs are reported; existing USNs are skipped unless “update existing” is selected.</>}
        onCommitted={() => void list.reload()} />
    </div>
  );
}

function StudentDialog({ s, programs, years, onClose, onSaved }: { s: Student | null; programs: Program[]; years: AcademicYear[]; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const [f, setF] = useState({ usn: s?.usn ?? "", full_name: s?.full_name ?? "", program_id: String(s?.program_id ?? programs[0]?.id ?? ""), batch_year: String(s?.batch_year ?? ""),
    current_semester: String(s?.current_semester ?? ""), section: s?.section ?? "", academic_year_id: String(s?.academic_year_id ?? ""), email: s?.email ?? "", is_active: s?.is_active ?? true });
  const [err, setErr] = useState<ApiErrorInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const usnErr = f.usn && !/^[A-Za-z0-9]{6,20}$/.test(f.usn.trim()) ? "6–20 letters/digits" : null;
  const save = async () => {
    setBusy(true); setErr(null);
    const n = (v: string) => (v === "" ? null : Number(v));
    const body = { full_name: f.full_name.trim(), batch_year: n(f.batch_year), current_semester: n(f.current_semester), section: f.section || null,
      academic_year_id: n(f.academic_year_id), email: f.email || null };
    try {
      if (s) await api.patch(`/students/${s.id}`, { ...body, is_active: f.is_active });
      else await api.post("/students", { ...body, usn: f.usn.trim(), program_id: Number(f.program_id) });
      toast.success(s ? "Student updated" : "Student added"); onSaved(); onClose();
    } catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  return (
    <Modal open onClose={onClose} title={s ? `Edit ${s.usn}` : "Add student"} footer={<>
      <Button variant="secondary" onClick={onClose}>Cancel</Button>
      <Button loading={busy} disabled={!f.full_name.trim() || (!s && (!f.usn || !!usnErr || !f.program_id))} onClick={save}>Save</Button></>}>
      {err && <div className="mb-3"><ErrorList message={err.message} errors={err.errors} /></div>}
      <div className="grid gap-3 sm:grid-cols-2">
        <TextInput label="USN" value={f.usn} disabled={!!s} onChange={(e) => setF({ ...f, usn: e.target.value.toUpperCase() })} error={usnErr} />
        <TextInput label="Full name" value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} />
        <SelectInput label="Program" value={f.program_id} disabled={!!s} onChange={(e) => setF({ ...f, program_id: e.target.value })}>
          {programs.map((p) => <option key={p.id} value={p.id}>{p.code}</option>)}</SelectInput>
        <SelectInput label="Academic year" value={f.academic_year_id} onChange={(e) => setF({ ...f, academic_year_id: e.target.value })}>
          <option value="">—</option>{years.map((y) => <option key={y.id} value={y.id}>{y.label}</option>)}</SelectInput>
        <TextInput label="Batch year" inputMode="numeric" value={f.batch_year} onChange={(e) => setF({ ...f, batch_year: e.target.value })} />
        <TextInput label="Current semester" inputMode="numeric" value={f.current_semester} onChange={(e) => setF({ ...f, current_semester: e.target.value })} />
        <TextInput label="Section" value={f.section} onChange={(e) => setF({ ...f, section: e.target.value.toUpperCase() })} />
        <TextInput label="Email" type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
        {s && <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.is_active} onChange={(e) => setF({ ...f, is_active: e.target.checked })} /> Active</label>}
      </div>
    </Modal>
  );
}
