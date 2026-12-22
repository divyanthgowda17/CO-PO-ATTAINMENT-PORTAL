import { ClipboardList, Lock, Pencil, Plus, Send, Settings2, Trash2, Unlock } from "lucide-react";
import { useState } from "react";
import { api, apiError, type ApiErrorInfo } from "@/api/client";
import type { Assessment, CO } from "@/api/types";
import { useAuth } from "@/auth/AuthContext";
import { Alert, Badge, Button, Card, EmptyState, ErrorList, ProgressBar, SelectInput, Spinner, TextInput, cx, fmt } from "@/components/ui";
import { Modal, useConfirm } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import { useApi } from "@/lib/useApi";
import type { TabProps } from "./OfferingPage";

export const TYPES = ["test", "quiz", "experiential", "assignment", "lab", "improvement", "other"];
const TYPE_LABEL: Record<string, string> = { test: "Test", quiz: "Quiz", experiential: "Experiential learning", assignment: "Assignment", lab: "Lab", improvement: "Improvement test", other: "Other", see: "SEE paper" };

const ruleText = (a: Assessment) => `${a.best_of_group && a.best_of_count ? ` · best ${a.best_of_count} of “${a.best_of_group}”` : ""}${a.scale_factor && a.scale_factor !== 1 ? ` · marks × ${fmt.num(a.scale_factor)}` : ""}`;

export function AssessmentsTab({ offering: off, goTo }: TabProps) {
  const { hasRole } = useAuth();
  const toast = useToast();
  const confirm = useConfirm();
  const list = useApi<Assessment[]>(`/offerings/${off.id}/assessments`);
  const cos = useApi<CO[]>(`/offerings/${off.id}/cos`);
  const [edit, setEdit] = useState<Assessment | "new" | null>(null);
  const [paper, setPaper] = useState<Assessment | null>(null);
  const [submitErr, setSubmitErr] = useState<ApiErrorInfo | null>(null);

  const submit = (a: Assessment) => confirm.ask({
    title: `Submit ${a.name}?`, confirmLabel: "Submit",
    message: "Submitting finalises the marks: they will be used in attainment calculations and can only be changed after an administrator reopens the assessment.",
    onConfirm: async () => {
      setSubmitErr(null);
      try { await api.post(`/assessments/${a.id}/submit`); toast.success(`${a.name} submitted`); list.reload(); }
      catch (e) { setSubmitErr(apiError(e)); }
    },
  });

  const items = list.data ?? [];
  return (
    <div className="space-y-4">
      {!cos.data?.length && !cos.loading && <Alert tone="warning">Define course outcomes first: every question must be mapped to at least one CO.</Alert>}
      {submitErr && <ErrorList message={submitErr.message} errors={submitErr.errors} />}
      <Card title="Assessments" subtitle={`CIE components${off.see_mode === "question_wise" ? " and the question-wise SEE paper" : ""}. Only submitted assessments are used in calculations (configurable).`}
        actions={off.can_edit && <Button size="sm" icon={<Plus className="h-3.5 w-3.5" />} onClick={() => setEdit("new")} disabled={!cos.data?.length}>New assessment</Button>}>
        {list.loading && !list.data ? <Spinner /> : !items.length ? (
          <EmptyState icon={<ClipboardList className="h-8 w-8" />} title="No assessments configured">Add Test 1, Quiz 1, Experiential Learning… then configure each question paper with CO mapping.</EmptyState>
        ) : (
          <div className="grid gap-3 lg:grid-cols-2">
            {items.map((a) => (
              <div key={a.id} className="rounded-lg border border-slate-200 p-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="flex flex-wrap items-center gap-2 font-semibold text-slate-800">{a.name}
                      <Badge tone={a.component === "SEE" ? "violet" : "blue"}>{a.component}</Badge>
                      <Badge tone={a.status === "submitted" ? "green" : "amber"}>{a.status === "submitted" ? <><Lock className="h-3 w-3" /> submitted</> : "draft"}</Badge>
                      {!a.include_in_attainment && <Badge tone="gray">excluded from attainment</Badge>}
                    </h3>
                    <p className="mt-0.5 text-xs text-slate-500">{TYPE_LABEL[a.assessment_type]} · max {a.max_marks} · {a.questions.length} {a.questions.length === 1 ? "entry" : "questions"}{ruleText(a)}{a.assessment_date ? ` · ${a.assessment_date}` : ""}</p>
                  </div>
                  {off.can_edit && a.status === "draft" && (
                    <div className="flex gap-1">
                      <Button size="sm" variant="ghost" aria-label={`Edit ${a.name}`} icon={<Pencil className="h-3.5 w-3.5" />} onClick={() => setEdit(a)} />
                      <Button size="sm" variant="ghost" aria-label={`Delete ${a.name}`} icon={<Trash2 className="h-3.5 w-3.5" />} onClick={() => confirm.ask({
                        title: `Delete ${a.name}?`, tone: "danger", confirmLabel: "Delete", message: "All questions and marks of this assessment will be permanently deleted.",
                        onConfirm: async () => { try { await api.delete(`/assessments/${a.id}`); toast.success(`${a.name} deleted`); list.reload(); } catch (e) { toast.fromError(e); } } })} />
                    </div>
                  )}
                </div>
                {a.questions.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1">
                    {a.questions.map((q) => (
                      <span key={q.id} className={cx("rounded border px-1.5 py-0.5 text-[11px]", q.co_codes.length ? "border-slate-200 bg-slate-50 text-slate-600" : "border-red-200 bg-red-50 text-red-700")}>
                        {/^\d/.test(q.label) ? `Q${q.label}` : q.label} · {fmt.num(q.max_marks)} · {q.co_codes.map((c, i) => (q.co_shares ? `${c} ${Math.round(q.co_shares[i] * 100)}%` : c)).join("/") || "no CO"}
                      </span>
                    ))}
                  </div>
                )}
                {a.validation.length > 0 && <Alert tone="warning" className="mt-3">{a.validation.join(" · ")}</Alert>}
                <div className="mt-3">
                  <div className="mb-1 flex justify-between text-xs text-slate-500">
                    <span>Marks entered: {a.progress.entered_cells}/{a.progress.required_cells} cells</span>
                    <span>{a.progress.absent} absent · {a.progress.exempt} exempt</span>
                  </div>
                  <ProgressBar value={a.progress.percent_complete} tone={a.progress.percent_complete === 100 ? "green" : "navy"} />
                </div>
                <div className="mt-3 flex flex-wrap gap-2">
                  {off.can_edit && a.status === "draft" && <Button size="sm" variant="secondary" icon={<Settings2 className="h-3.5 w-3.5" />} onClick={() => setPaper(a)}>Questions &amp; CO mapping</Button>}
                  <Button size="sm" variant="secondary" disabled={!a.questions.length} onClick={() => goTo("marks", { assessment: String(a.id) })}>{a.status === "draft" && off.can_edit ? "Enter marks" : "View marks"}</Button>
                  {off.can_edit && a.status === "draft" && <Button size="sm" icon={<Send className="h-3.5 w-3.5" />} onClick={() => submit(a)}>Submit</Button>}
                  {hasRole("admin") && a.status === "submitted" && <Button size="sm" variant="secondary" icon={<Unlock className="h-3.5 w-3.5" />} onClick={() => confirm.ask({
                    title: `Reopen ${a.name}?`, confirmLabel: "Reopen", message: "The assessment returns to draft so the faculty can correct marks. The action is recorded in the audit log.",
                    onConfirm: async () => { try { await api.post(`/assessments/${a.id}/reopen`); toast.success(`${a.name} reopened`); list.reload(); } catch (e) { toast.fromError(e); } } })}>Reopen</Button>}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
      {confirm.dialog}
      {edit && <AssessmentDialog offeringId={off.id} seeAllowed={off.see_mode === "question_wise"} a={edit === "new" ? null : edit}
        onClose={() => setEdit(null)} onSaved={(a) => { list.reload(); if (edit === "new") setPaper(a); }} />}
      {paper && cos.data && <QuestionEditor a={paper} cos={cos.data} onClose={() => setPaper(null)} onSaved={list.reload} />}
    </div>
  );
}

function AssessmentDialog({ offeringId, a, seeAllowed, onClose, onSaved }: { offeringId: number; a: Assessment | null; seeAllowed: boolean; onClose: () => void; onSaved: (a: Assessment) => void }) {
  const toast = useToast();
  const [f, setF] = useState({ name: a?.name ?? "", component: a?.component ?? "CIE", type: a?.assessment_type ?? "test", max: a?.max_marks?.toString() ?? "",
    date: a?.assessment_date ?? "", include: a?.include_in_attainment ?? true,
    scale: String(a?.scale_factor ?? 1), group: a?.best_of_group ?? "", best: a?.best_of_count?.toString() ?? "" });
  const [err, setErr] = useState<ApiErrorInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const maxErr = f.max && (isNaN(Number(f.max)) || Number(f.max) <= 0) ? "Must be a positive number" : null;
  const scaleErr = !(Number(f.scale) > 0 && Number(f.scale) <= 10) ? "Between 0 and 10" : null;
  const bestErr = f.group.trim() && !(Number.isInteger(Number(f.best)) && Number(f.best) >= 1) ? "How many count?" : null;
  const save = async () => {
    setBusy(true); setErr(null);
    const group = f.group.trim() || null;
    const body = { name: f.name.trim(), assessment_type: f.component === "SEE" ? "see" : f.type, max_marks: Number(f.max), assessment_date: f.date || null, include_in_attainment: f.include,
      scale_factor: Number(f.scale), best_of_group: group, best_of_count: group ? Number(f.best) : null };
    try {
      const r = a ? await api.patch<Assessment>(`/assessments/${a.id}`, body) : await api.post<Assessment>(`/offerings/${offeringId}/assessments`, { ...body, component: f.component });
      toast.success(a ? "Assessment updated" : "Assessment created", a ? undefined : "Now configure its questions and CO mapping.");
      onSaved(r.data); onClose();
    } catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  return (
    <Modal open onClose={onClose} title={a ? `Edit ${a.name}` : "New assessment"} footer={<>
      <Button variant="secondary" onClick={onClose}>Cancel</Button>
      <Button loading={busy} disabled={!f.name.trim() || !f.max || !!maxErr || !!scaleErr || !!bestErr} onClick={save}>Save</Button>
    </>}>
      {err && <div className="mb-3"><ErrorList message={err.message} errors={err.errors} /></div>}
      <div className="grid gap-3 sm:grid-cols-2">
        <TextInput label="Name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="e.g. Test 1" />
        {!a && seeAllowed && <SelectInput label="Component" value={f.component} onChange={(e) => setF({ ...f, component: e.target.value as "CIE" | "SEE" })}>
          <option value="CIE">CIE</option><option value="SEE">SEE (question paper)</option></SelectInput>}
        {f.component === "CIE" && <SelectInput label="Type" value={f.type} onChange={(e) => setF({ ...f, type: e.target.value })}>
          {TYPES.map((t) => <option key={t} value={t}>{TYPE_LABEL[t]}</option>)}</SelectInput>}
        <TextInput label="Maximum marks" inputMode="decimal" value={f.max} onChange={(e) => setF({ ...f, max: e.target.value })} error={maxErr} />
        <TextInput label="Date" type="date" value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} />
        {f.component === "CIE" && <>
          <TextInput label="Multiply marks by" inputMode="decimal" value={f.scale} onChange={(e) => setF({ ...f, scale: e.target.value })} error={scaleErr} hint="1 = as awarded. 0.5 = a 50-mark test counted as 25" />
          <TextInput label="Best-of group (optional)" value={f.group} onChange={(e) => setF({ ...f, group: e.target.value })} hint="Give competing tests the same name, e.g. CIE tests" />
          {f.group.trim() && <TextInput label="How many of the group count" inputMode="numeric" value={f.best} onChange={(e) => setF({ ...f, best: e.target.value })} error={bestErr} hint="Use the same number for every test in the group" />}
        </>}
        <label className="flex items-center gap-2 text-sm text-slate-700 sm:col-span-2">
          <input type="checkbox" checked={f.include} onChange={(e) => setF({ ...f, include: e.target.checked })} /> Include in attainment calculation
        </label>
      </div>
    </Modal>
  );
}

interface QRow { label: string; max: string; cos: number[]; shares: Record<number, string> }
const splitOf = (r: QRow) => (r.cos.length > 1 && r.cos.some((c) => (r.shares[c] ?? "").trim() !== "") ? r.cos.map((c) => Number(r.shares[c]) / 100) : null);
export function QuestionEditor({ a, cos, onClose, onSaved }: { a: Assessment; cos: CO[]; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const [rows, setRows] = useState<QRow[]>(a.questions.length ? a.questions.map((q) => ({ label: q.label, max: String(q.max_marks), cos: q.co_ids,
    shares: q.co_shares ? Object.fromEntries(q.co_ids.map((id, i) => [id, String(Math.round(q.co_shares![i] * 1e8) / 1e6)])) : {} })) : [{ label: "1", max: "", cos: [], shares: {} }]);
  const [err, setErr] = useState<ApiErrorInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const total = rows.reduce((s, r) => s + (Number(r.max) || 0), 0);
  const labels = rows.map((r) => r.label.trim().toLowerCase());
  const rowErr = (r: QRow, i: number) => !r.label.trim() ? "Label required" : labels.indexOf(r.label.trim().toLowerCase()) !== i ? "Duplicate label"
    : !(Number(r.max) > 0) ? "Max > 0" : !r.cos.length ? "Map at least one CO"
    : splitOf(r)?.some((s) => !(s > 0)) ? "Give every mapped CO a share, or leave all blank" : (splitOf(r) ?? []).reduce((x, s) => x + s, 0) > 1.0001 ? "Shares add up to more than 100%" : null;
  const anyErr = rows.some((r, i) => rowErr(r, i));
  const upd = (i: number, p: Partial<QRow>) => setRows(rows.map((r, j) => (j === i ? { ...r, ...p } : r)));
  const save = async () => {
    setBusy(true); setErr(null);
    try {
      await api.put(`/assessments/${a.id}/questions`, { questions: rows.map((r) => ({ label: r.label.trim(), max_marks: Number(r.max), co_ids: r.cos, co_shares: splitOf(r) })) });
      toast.success("Question paper saved"); onSaved(); onClose();
    } catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  return (
    <Modal open onClose={onClose} title={`${a.name}: questions & CO mapping`} size="lg" footer={<>
      <span className={cx("mr-auto self-center text-sm", total === a.max_marks ? "text-emerald-700" : "text-amber-700")}>
        Total {total} / assessment maximum {a.max_marks}{total !== a.max_marks && " — totals must match before submission"}
      </span>
      <Button variant="secondary" onClick={onClose}>Cancel</Button>
      <Button loading={busy} disabled={anyErr || !rows.length} onClick={save}>Save questions</Button>
    </>}>
      {err && <div className="mb-3"><ErrorList message={err.message} errors={err.errors} /></div>}
      <p className="mb-3 text-xs text-slate-500">Questions are matched by label, so marks already entered for an unchanged label are kept. A question mapped to several COs is divided by the shares you enter; without shares, the calculation rules decide.</p>
      <div className="overflow-x-auto">
        <table className="table-base">
          <thead><tr><th className="th">Label</th><th className="th">Max marks</th><th className="th">Course outcomes</th><th className="th" /></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {rows.map((r, i) => {
              const e = rowErr(r, i);
              return (
                <tr key={i}>
                  <td className="px-2 py-1.5"><input aria-label={`Question ${i + 1} label`} className="input w-20" value={r.label} onChange={(ev) => upd(i, { label: ev.target.value })} /></td>
                  <td className="px-2 py-1.5"><input aria-label={`Question ${i + 1} max marks`} className="input w-24" inputMode="decimal" value={r.max} onChange={(ev) => upd(i, { max: ev.target.value })} /></td>
                  <td className="px-2 py-1.5">
                    <div className="flex flex-wrap gap-1.5">
                      {cos.map((c) => (
                        <label key={c.id} className={cx("inline-flex cursor-pointer items-center gap-1 rounded border px-2 py-1 text-xs", r.cos.includes(c.id) ? "border-navy-400 bg-navy-50 text-navy-800" : "border-slate-200 text-slate-600")} title={c.description}>
                          <input type="checkbox" className="h-3 w-3" checked={r.cos.includes(c.id)} onChange={() => upd(i, { cos: r.cos.includes(c.id) ? r.cos.filter((x) => x !== c.id) : [...r.cos, c.id] })} />{c.code}
                        </label>
                      ))}
                    </div>
                    {r.cos.length > 1 && (
                      <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-slate-600">
                        <span>Share of marks (optional):</span>
                        {cos.filter((c) => r.cos.includes(c.id)).map((c) => (
                          <label key={c.id} className="inline-flex items-center gap-1">{c.code}
                            <input aria-label={`Question ${i + 1} ${c.code} share`} className="input h-7 w-16 px-1.5 py-0.5 text-xs" inputMode="decimal" value={r.shares[c.id] ?? ""}
                              onChange={(ev) => upd(i, { shares: { ...r.shares, [c.id]: ev.target.value } })} />%</label>
                        ))}
                      </div>
                    )}
                    {e && <p className="mt-1 text-xs text-red-600">{e}</p>}
                  </td>
                  <td className="px-2 py-1.5"><Button size="sm" variant="ghost" aria-label={`Remove question ${r.label}`} icon={<Trash2 className="h-3.5 w-3.5" />} onClick={() => setRows(rows.filter((_, j) => j !== i))} /></td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <Button className="mt-3" size="sm" variant="secondary" icon={<Plus className="h-3.5 w-3.5" />} onClick={() => setRows([...rows, { label: String(rows.length + 1), max: rows.at(-1)?.max ?? "", cos: rows.at(-1)?.cos ?? [], shares: {} }])}>Add question</Button>
    </Modal>
  );
}
