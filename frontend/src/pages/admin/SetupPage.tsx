import { Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { api, apiError, type ApiErrorInfo } from "@/api/client";
import type { AcademicYear, Department, PO, Program, Semester } from "@/api/types";
import { Badge, Button, Card, ErrorList, PageHeader, SelectInput, Spinner, TextArea, TextInput } from "@/components/ui";
import { Modal, useConfirm } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import { useApi } from "@/lib/useApi";

/** Small reusable "create" dialog: renders fields, posts the body, reports server validation errors. */
function useCreate() {
  const toast = useToast();
  const [err, setErr] = useState<ApiErrorInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<unknown>, ok: string, done: () => void) => {
    setBusy(true); setErr(null);
    try { await fn(); toast.success(ok); done(); } catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  return { err, busy, run, clear: () => setErr(null) };
}

export function SetupPage() {
  const depts = useApi<Department[]>("/departments");
  const programs = useApi<Program[]>("/programs");
  const years = useApi<AcademicYear[]>("/academic-years");
  const sems = useApi<Semester[]>("/semesters");
  const [dlg, setDlg] = useState<null | "dept" | "program" | "year" | "sem">(null);
  const [progForPo, setProgForPo] = useState<string>("");
  const pid = progForPo || String(programs.data?.[0]?.id ?? "");

  return (
    <div>
      <PageHeader title="Academic setup" subtitle="Departments, programs and their program outcomes, academic years and semesters." />
      <div className="grid gap-4 xl:grid-cols-2">
        <Card title="Departments" actions={<Button size="sm" icon={<Plus className="h-3.5 w-3.5" />} onClick={() => setDlg("dept")}>Add</Button>}>
          {depts.loading ? <Spinner /> : <SimpleList rows={(depts.data ?? []).map((d) => [d.code, d.name])} />}
        </Card>
        <Card title="Programs" actions={<Button size="sm" icon={<Plus className="h-3.5 w-3.5" />} onClick={() => setDlg("program")} disabled={!depts.data?.length}>Add</Button>}>
          {programs.loading ? <Spinner /> : <SimpleList rows={(programs.data ?? []).map((p) => [p.code, p.name, depts.data?.find((d) => d.id === p.department_id)?.code ?? ""])} />}
        </Card>
        <Card title="Academic years" actions={<Button size="sm" icon={<Plus className="h-3.5 w-3.5" />} onClick={() => setDlg("year")}>Add</Button>}>
          {years.loading ? <Spinner /> : <SimpleList rows={(years.data ?? []).map((y) => [y.label, `${y.start_date ?? "?"} → ${y.end_date ?? "?"}`, y.is_current ? <Badge tone="green">current</Badge> : ""])} />}
        </Card>
        <Card title="Semesters" actions={<Button size="sm" icon={<Plus className="h-3.5 w-3.5" />} onClick={() => setDlg("sem")} disabled={!years.data?.length}>Add</Button>}>
          {sems.loading ? <Spinner /> : <SimpleList rows={(sems.data ?? []).map((s) => [s.academic_year_label ?? "", s.label, `#${s.number}`])} />}
        </Card>
      </div>
      <div className="mt-4">
        {programs.data?.length ? (
          <ProgramOutcomes key={pid} programId={Number(pid)} selector={
            <select aria-label="Program" className="input h-8 w-40 py-1 text-xs" value={pid} onChange={(e) => setProgForPo(e.target.value)}>
              {programs.data.map((p) => <option key={p.id} value={p.id}>{p.code}</option>)}
            </select>} />
        ) : null}
      </div>
      {dlg === "dept" && <DeptDialog onClose={() => setDlg(null)} onDone={depts.reload} />}
      {dlg === "program" && <ProgramDialog depts={depts.data ?? []} onClose={() => setDlg(null)} onDone={programs.reload} />}
      {dlg === "year" && <YearDialog onClose={() => setDlg(null)} onDone={years.reload} />}
      {dlg === "sem" && <SemDialog years={years.data ?? []} onClose={() => setDlg(null)} onDone={sems.reload} />}
    </div>
  );
}

function SimpleList({ rows }: { rows: React.ReactNode[][] }) {
  if (!rows.length) return <p className="text-sm text-slate-500">None yet.</p>;
  return (
    <ul className="divide-y divide-slate-100 text-sm">
      {rows.map((r, i) => <li key={i} className="flex items-center gap-3 py-2">{r.map((c, j) => <span key={j} className={j === 0 ? "w-24 font-medium text-slate-800" : "text-slate-600"}>{c}</span>)}</li>)}
    </ul>
  );
}

function Dlg({ title, c, onClose, onSave, disabled, children }: { title: string; c: ReturnType<typeof useCreate>; onClose: () => void; onSave: () => void; disabled?: boolean; children: React.ReactNode }) {
  return (
    <Modal open onClose={onClose} title={title} footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button loading={c.busy} disabled={disabled} onClick={onSave}>Save</Button></>}>
      {c.err && <div className="mb-3"><ErrorList message={c.err.message} errors={c.err.errors} /></div>}
      <div className="grid gap-3 sm:grid-cols-2">{children}</div>
    </Modal>
  );
}

function DeptDialog({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const c = useCreate(); const [f, setF] = useState({ code: "", name: "" });
  return <Dlg title="Add department" c={c} onClose={onClose} disabled={!f.code || f.name.length < 2} onSave={() => c.run(() => api.post("/departments", f), "Department added", () => { onDone(); onClose(); })}>
    <TextInput label="Code" value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} /><TextInput label="Name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Dlg>;
}
function ProgramDialog({ depts, onClose, onDone }: { depts: Department[]; onClose: () => void; onDone: () => void }) {
  const c = useCreate(); const [f, setF] = useState({ code: "", name: "", department_id: String(depts[0]?.id ?? "") });
  return <Dlg title="Add program" c={c} onClose={onClose} disabled={!f.code || f.name.length < 2} onSave={() => c.run(() => api.post("/programs", { ...f, department_id: Number(f.department_id) }), "Program added", () => { onDone(); onClose(); })}>
    <TextInput label="Code" value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} /><TextInput label="Name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
    <SelectInput label="Department" value={f.department_id} onChange={(e) => setF({ ...f, department_id: e.target.value })}>{depts.map((d) => <option key={d.id} value={d.id}>{d.code}</option>)}</SelectInput></Dlg>;
}
function YearDialog({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const c = useCreate(); const [f, setF] = useState({ label: "", start_date: "", end_date: "", is_current: false });
  const labelErr = f.label && !/^\d{4}-\d{2,4}$/.test(f.label) ? "Format 2025-26" : null;
  return <Dlg title="Add academic year" c={c} onClose={onClose} disabled={!f.label || !!labelErr} onSave={() => c.run(() => api.post("/academic-years", { ...f, start_date: f.start_date || null, end_date: f.end_date || null }), "Academic year added", () => { onDone(); onClose(); })}>
    <TextInput label="Label" placeholder="2025-26" value={f.label} error={labelErr} onChange={(e) => setF({ ...f, label: e.target.value })} />
    <label className="mt-6 flex items-center gap-2 text-sm"><input type="checkbox" checked={f.is_current} onChange={(e) => setF({ ...f, is_current: e.target.checked })} /> Current year</label>
    <TextInput label="Start date" type="date" value={f.start_date} onChange={(e) => setF({ ...f, start_date: e.target.value })} />
    <TextInput label="End date" type="date" value={f.end_date} onChange={(e) => setF({ ...f, end_date: e.target.value })} /></Dlg>;
}
function SemDialog({ years, onClose, onDone }: { years: AcademicYear[]; onClose: () => void; onDone: () => void }) {
  const c = useCreate(); const roman = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"];
  const [f, setF] = useState({ academic_year_id: String(years[0]?.id ?? ""), number: "1", label: "I Semester" });
  return <Dlg title="Add semester" c={c} onClose={onClose} disabled={!f.label} onSave={() => c.run(() => api.post("/semesters", { ...f, academic_year_id: Number(f.academic_year_id), number: Number(f.number) }), "Semester added", () => { onDone(); onClose(); })}>
    <SelectInput label="Academic year" value={f.academic_year_id} onChange={(e) => setF({ ...f, academic_year_id: e.target.value })}>{years.map((y) => <option key={y.id} value={y.id}>{y.label}</option>)}</SelectInput>
    <SelectInput label="Number" value={f.number} onChange={(e) => setF({ ...f, number: e.target.value, label: `${roman[Number(e.target.value) - 1]} Semester` })}>{roman.map((r, i) => <option key={r} value={i + 1}>{i + 1}</option>)}</SelectInput>
    <TextInput label="Label" value={f.label} onChange={(e) => setF({ ...f, label: e.target.value })} /></Dlg>;
}

function ProgramOutcomes({ programId, selector }: { programId: number; selector: React.ReactNode }) {
  const toast = useToast();
  const confirm = useConfirm();
  const pos = useApi<PO[]>(`/programs/${programId}/outcomes`);
  const [edit, setEdit] = useState<PO | "new" | null>(null);
  return (
    <Card title={<span className="flex items-center gap-2">Program outcomes {selector}</span>} subtitle="Enter the program's approved PO / PSO statements. CO–PO articulation is defined per course offering."
      actions={<Button size="sm" icon={<Plus className="h-3.5 w-3.5" />} onClick={() => setEdit("new")}>Add PO / PSO</Button>}>
      {pos.loading ? <Spinner /> : (
        <ul className="divide-y divide-slate-100">
          {(pos.data ?? []).map((p) => (
            <li key={p.id} className="flex items-start gap-3 py-2 text-sm">
              <Badge tone={p.kind === "PSO" ? "violet" : "blue"}>{p.code}</Badge>
              <div className="flex-1"><p className="font-medium text-slate-800">{p.title}</p>{p.description && <p className="text-xs text-slate-500">{p.description}</p>}</div>
              <Button size="sm" variant="ghost" aria-label={`Edit ${p.code}`} icon={<Pencil className="h-3.5 w-3.5" />} onClick={() => setEdit(p)} />
              <Button size="sm" variant="ghost" aria-label={`Delete ${p.code}`} icon={<Trash2 className="h-3.5 w-3.5" />} onClick={() => confirm.ask({ title: `Delete ${p.code}?`, tone: "danger", confirmLabel: "Delete",
                message: "CO–PO mappings to this outcome in every course offering will be removed.", onConfirm: async () => { try { await api.delete(`/program-outcomes/${p.id}`); toast.success(`${p.code} deleted`); pos.reload(); } catch (e) { toast.fromError(e); } } })} />
            </li>
          ))}
          {!pos.data?.length && <li className="py-4 text-sm text-slate-500">No program outcomes defined.</li>}
        </ul>
      )}
      {confirm.dialog}
      {edit && <PoDialog programId={programId} po={edit === "new" ? null : edit} next={(pos.data?.filter((p) => p.kind === "PO").length ?? 0) + 1} onClose={() => setEdit(null)} onDone={pos.reload} />}
    </Card>
  );
}

function PoDialog({ programId, po, next, onClose, onDone }: { programId: number; po: PO | null; next: number; onClose: () => void; onDone: () => void }) {
  const c = useCreate();
  const [f, setF] = useState({ code: po?.code ?? `PO${next}`, title: po?.title ?? "", description: po?.description ?? "", kind: po?.kind ?? "PO", order: po?.order ?? next });
  const codeErr = /^(PO|PSO)\d{1,2}$/.test(f.code) ? null : "PO1… or PSO1…";
  return <Dlg title={po ? `Edit ${po.code}` : "Add program outcome"} c={c} onClose={onClose} disabled={!!codeErr || f.title.length < 2}
    onSave={() => c.run(() => (po ? api.put(`/program-outcomes/${po.id}`, f) : api.post(`/programs/${programId}/outcomes`, f)), "Program outcome saved", () => { onDone(); onClose(); })}>
    <TextInput label="Code" value={f.code} error={codeErr} onChange={(e) => setF({ ...f, code: e.target.value.toUpperCase(), kind: e.target.value.toUpperCase().startsWith("PSO") ? "PSO" : "PO" })} />
    <TextInput label="Order" inputMode="numeric" value={String(f.order)} onChange={(e) => setF({ ...f, order: Number(e.target.value) || 0 })} />
    <TextInput className="sm:col-span-2" label="Title" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
    <TextArea className="sm:col-span-2" label="Statement" rows={3} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></Dlg>;
}
