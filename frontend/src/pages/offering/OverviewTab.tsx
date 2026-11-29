import { CheckCircle2, CircleAlert, CircleX, Upload, UserMinus, UserPlus, Users } from "lucide-react";
import { useState } from "react";
import { api } from "@/api/client";
import type { CalcConfig, Enrolment, Readiness, Student, User } from "@/api/types";
import { useAuth } from "@/auth/AuthContext";
import { ImportWizard } from "@/components/ImportWizard";
import { Badge, Button, Card, EmptyState, ProgressBar, SelectInput, Spinner, TextInput } from "@/components/ui";
import { DataTable } from "@/components/ui/DataTable";
import { Modal, useConfirm } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import { useApi } from "@/lib/useApi";
import type { TabProps } from "./OfferingPage";

const ELIG_LABEL = { eligible: "Eligible", nsar: "NSAR", nssr: "NSSR", withdrawn: "Withdrawn" };

export function OverviewTab({ offering: off, reloadOffering, goTo }: TabProps) {
  const { hasRole } = useAuth();
  const toast = useToast();
  const confirm = useConfirm();
  const isAdmin = hasRole("admin");
  const readiness = useApi<Readiness>(`/offerings/${off.id}/readiness`);
  const roster = useApi<Enrolment[]>(`/offerings/${off.id}/enrolments`);
  const configs = useApi<CalcConfig[]>(isAdmin ? "/configs" : null);
  const faculty = useApi<User[]>(isAdmin ? "/users?role=faculty" : null);
  const [assignId, setAssignId] = useState("");
  const [enrolOpen, setEnrolOpen] = useState(false);
  const [importOpen, setImportOpen] = useState(false);

  const patch = async (body: Record<string, unknown>, msg: string) => {
    try { await api.patch(`/offerings/${off.id}`, body); toast.success(msg); reloadOffering(); readiness.reload(); } catch (e) { toast.fromError(e); }
  };
  const setEligibility = async (e: Enrolment, eligibility: string) => {
    try { await api.patch(`/offerings/${off.id}/enrolments/${e.id}`, { eligibility }); toast.success(`${e.usn} marked ${ELIG_LABEL[eligibility as keyof typeof ELIG_LABEL]}`); roster.reload(); }
    catch (err) { toast.fromError(err); }
  };

  return (
    <div className="grid gap-4 xl:grid-cols-3">
      <div className="space-y-4 xl:col-span-1">
        <Card title="Data readiness" subtitle="What is needed before attainment can be calculated">
          {readiness.loading && !readiness.data ? <Spinner /> : readiness.data && (
            <>
              <div className="mb-3 flex items-center gap-3"><ProgressBar value={readiness.data.percent} tone={readiness.data.complete ? "green" : readiness.data.can_calculate ? "amber" : "red"} /><span className="text-sm font-medium">{readiness.data.percent}%</span></div>
              <ul className="space-y-2">
                {readiness.data.checks.map((c) => (
                  <li key={c.key} className="flex gap-2 text-sm">
                    {c.ok ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" aria-label="Done" /> : c.level === "error"
                      ? <CircleX className="mt-0.5 h-4 w-4 shrink-0 text-red-600" aria-label="Required" /> : <CircleAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-label="Warning" />}
                    <div><p className="text-slate-700">{c.label}</p>{c.detail && <p className="text-xs text-slate-500">{c.detail}</p>}</div>
                  </li>
                ))}
              </ul>
              <Button className="mt-4 w-full" variant="secondary" onClick={() => goTo("attainment")}>Go to attainment</Button>
            </>
          )}
        </Card>

        <Card title="Settings">
          <div className="space-y-3">
            <SelectInput label="SEE data format" value={off.see_mode} disabled={!off.can_edit}
              hint={off.see_mode === "co_wise" ? "SEE results are uploaded as CO-wise percentages." : "SEE is recorded as a question paper with question-to-CO mapping."}
              onChange={(e) => patch({ see_mode: e.target.value }, "SEE format updated")}>
              <option value="co_wise">CO-wise scores</option><option value="question_wise">Question-wise marks</option>
            </SelectInput>
            {isAdmin && (
              <>
                <SelectInput label="Calculation rules" value={off.calculation_config_id ?? ""} onChange={(e) => patch({ calculation_config_id: e.target.value ? Number(e.target.value) : null }, "Calculation rules updated")}
                  hint="Empty = institution default configuration.">
                  <option value="">Institution default</option>
                  {(configs.data ?? []).filter((c) => c.status !== "archived").map((c) => <option key={c.id} value={c.id}>{c.name} v{c.version} ({c.status})</option>)}
                </SelectInput>
                <SelectInput label="Status" value={off.status} onChange={(e) => patch({ status: e.target.value }, "Status updated")} hint="Closed offerings are read-only for faculty.">
                  <option value="active">Active</option><option value="closed">Closed</option>
                </SelectInput>
              </>
            )}
            <BatchLabel key={off.batch_label ?? ""} value={off.batch_label ?? ""} disabled={!off.can_edit} onSave={(v) => patch({ batch_label: v || null }, "Batch label saved")} />
          </div>
        </Card>

        <Card title="Faculty">
          {off.faculty.length === 0 ? <p className="text-sm text-amber-700">No faculty assigned.</p> : (
            <ul className="divide-y divide-slate-100">
              {off.faculty.map((f) => (
                <li key={f.id} className="flex items-center justify-between py-2 text-sm">
                  <div><p className="font-medium text-slate-800">{f.user_name}</p><p className="text-xs text-slate-500">{f.user_email} · {f.role}</p></div>
                  {isAdmin && <Button size="sm" variant="ghost" aria-label={`Unassign ${f.user_name}`} icon={<UserMinus className="h-4 w-4" />}
                    onClick={() => confirm.ask({ title: "Remove faculty assignment?", message: `${f.user_name} will lose access to this course offering.`, tone: "danger", confirmLabel: "Remove",
                      onConfirm: async () => { try { await api.delete(`/offerings/${off.id}/faculty/${f.id}`); toast.success("Faculty unassigned"); reloadOffering(); } catch (e) { toast.fromError(e); } } })} />}
                </li>
              ))}
            </ul>
          )}
          {isAdmin && (
            <div className="mt-3 flex gap-2">
              <select aria-label="Faculty to assign" className="input" value={assignId} onChange={(e) => setAssignId(e.target.value)}>
                <option value="">Select faculty…</option>
                {(faculty.data ?? []).filter((u) => u.is_active && !off.faculty.some((f) => f.user_id === u.id)).map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}
              </select>
              <Button disabled={!assignId} onClick={async () => {
                try { await api.post(`/offerings/${off.id}/faculty`, { user_id: Number(assignId) }); toast.success("Faculty assigned"); setAssignId(""); reloadOffering(); } catch (e) { toast.fromError(e); }
              }}>Assign</Button>
            </div>
          )}
        </Card>
      </div>

      <Card className="xl:col-span-2" title={`Student roster (${roster.data?.length ?? 0})`}
        subtitle={off.course_type === "elective" ? "Elective: only students registered for this elective are included in calculations." : "NSAR / NSSR / withdrawn students are handled by the configured exclusion policy."}
        actions={isAdmin && <>
          <Button size="sm" variant="secondary" icon={<Upload className="h-3.5 w-3.5" />} onClick={() => setImportOpen(true)}>Import {off.course_type === "elective" ? "registrations" : "enrolments"}</Button>
          <Button size="sm" icon={<UserPlus className="h-3.5 w-3.5" />} onClick={() => setEnrolOpen(true)}>Add students</Button>
        </>}>
        {roster.loading && !roster.data ? <Spinner /> : !roster.data?.length ? (
          <EmptyState icon={<Users className="h-8 w-8" />} title="No students enrolled">{isAdmin ? "Add students from the master list or import a roster file." : "The administrator has not enrolled students yet."}</EmptyState>
        ) : (
          <DataTable rows={roster.data} rowKey={(e) => e.id} dense pageSize={20} columns={[
            { key: "usn", header: "USN", render: (e) => <span className="font-mono text-xs">{e.usn}</span> },
            { key: "full_name", header: "Name" },
            { key: "registration_type", header: "Registration", render: (e) => <Badge tone={e.registration_type === "elective" ? "violet" : "gray"}>{e.registration_type}</Badge> },
            { key: "eligibility", header: "Eligibility", render: (e) => off.can_edit ? (
              <select aria-label={`Eligibility of ${e.usn}`} className="input h-8 w-32 py-1 text-xs" value={e.eligibility} onChange={(ev) => setEligibility(e, ev.target.value)}>
                {Object.entries(ELIG_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>) : <Badge tone={e.eligibility === "eligible" ? "green" : "amber"}>{ELIG_LABEL[e.eligibility]}</Badge> },
            ...(isAdmin ? [{ key: "actions", header: "", sortable: false, render: (e: Enrolment) => (
              <Button size="sm" variant="ghost" aria-label={`Remove ${e.usn}`} icon={<UserMinus className="h-3.5 w-3.5" />}
                onClick={() => confirm.ask({ title: `Remove ${e.usn} from this offering?`, message: "Marks already recorded for this student remain stored but the student will no longer be part of this course.",
                  tone: "danger", confirmLabel: "Remove", onConfirm: async () => { try { await api.delete(`/offerings/${off.id}/enrolments/${e.id}`); toast.success("Student removed"); roster.reload(); reloadOffering(); } catch (err) { toast.fromError(err); } } })} />) }] : []),
          ]} />
        )}
      </Card>
      {confirm.dialog}
      {enrolOpen && <EnrolDialog offeringId={off.id} elective={off.course_type === "elective"} enrolled={new Set((roster.data ?? []).map((e) => e.student_id))}
        onClose={() => setEnrolOpen(false)} onDone={() => { roster.reload(); reloadOffering(); readiness.reload(); }} />}
      <ImportWizard open={importOpen} onClose={() => setImportOpen(false)} kind="enrolments" offeringId={off.id}
        title={off.course_type === "elective" ? "Import elective registrations" : "Import enrolments"}
        help="Upload a file with a USN column. Students must already exist in the student master list. Already-enrolled students are skipped."
        onCommitted={() => { roster.reload(); reloadOffering(); readiness.reload(); }} />
    </div>
  );
}

function BatchLabel({ value, disabled, onSave }: { value: string; disabled: boolean; onSave: (v: string) => void }) {
  const [v, setV] = useState(value);
  return (
    <div className="flex items-end gap-2">
      <TextInput className="flex-1" label="Batch label" value={v} disabled={disabled} onChange={(e) => setV(e.target.value)} placeholder="e.g. 2024 Batch" />
      <Button variant="secondary" disabled={disabled || v === value} onClick={() => onSave(v)}>Save</Button>
    </div>
  );
}

function EnrolDialog({ offeringId, elective, enrolled, onClose, onDone }: { offeringId: number; elective: boolean; enrolled: Set<number>; onClose: () => void; onDone: () => void }) {
  const toast = useToast();
  const [search, setSearch] = useState("");
  const [picked, setPicked] = useState<Set<number>>(new Set());
  const [busy, setBusy] = useState(false);
  const { data, loading } = useApi<{ items: Student[]; total: number }>(`/students?page_size=200${search ? `&search=${encodeURIComponent(search)}` : ""}`);
  const avail = (data?.items ?? []).filter((s) => !enrolled.has(s.id) && s.is_active);
  const toggle = (id: number) => { const n = new Set(picked); if (n.has(id)) n.delete(id); else n.add(id); setPicked(n); };
  return (
    <Modal open onClose={onClose} title={elective ? "Register students for this elective" : "Enrol students"} size="lg" footer={<>
      <Button variant="secondary" onClick={onClose}>Cancel</Button>
      <Button loading={busy} disabled={!picked.size} onClick={async () => {
        setBusy(true);
        try {
          const r = await api.post(`/offerings/${offeringId}/enrolments`, { student_ids: [...picked], registration_type: elective ? "elective" : "regular" });
          toast.success(`${r.data.added} students added`); onDone(); onClose();
        } catch (e) { toast.fromError(e); } finally { setBusy(false); }
      }}>Add {picked.size || ""} selected</Button>
    </>}>
      <TextInput label="Search students" placeholder="USN or name" value={search} onChange={(e) => setSearch(e.target.value)} />
      <div className="mt-3 flex items-center justify-between text-xs text-slate-500">
        <span>{avail.length} available (showing up to 200)</span>
        <button type="button" className="font-medium text-navy-700 hover:underline" onClick={() => setPicked(new Set(avail.map((s) => s.id)))}>Select all shown</button>
      </div>
      {loading ? <Spinner /> : (
        <ul className="mt-2 max-h-80 divide-y divide-slate-100 overflow-auto rounded border border-slate-200">
          {avail.map((s) => (
            <li key={s.id}><label className="flex cursor-pointer items-center gap-3 px-3 py-2 text-sm hover:bg-slate-50">
              <input type="checkbox" checked={picked.has(s.id)} onChange={() => toggle(s.id)} />
              <span className="font-mono text-xs">{s.usn}</span><span>{s.full_name}</span>
              <span className="ml-auto text-xs text-slate-400">{s.batch_year ?? ""} {s.section ?? ""}</span>
            </label></li>
          ))}
          {!avail.length && <li className="px-3 py-6 text-center text-sm text-slate-500">No matching students who are not already enrolled.</li>}
        </ul>
      )}
    </Modal>
  );
}
