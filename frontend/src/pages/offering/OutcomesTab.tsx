import { Pencil, Plus, Save, Trash2, Undo2 } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { api } from "@/api/client";
import type { CO, Matrix, RunDetail, RunSummary } from "@/api/types";
import { RunGraphs } from "@/components/RunGraphs";
import { Alert, Button, Card, EmptyState, ErrorList, Spinner, TextArea, TextInput, cx, fmt } from "@/components/ui";
import { Modal, useConfirm } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import { apiError, type ApiErrorInfo } from "@/api/client";
import { useApi } from "@/lib/useApi";
import type { TabProps } from "./OfferingPage";

/** Darker = stronger link. The number is always shown, so colour is only a second cue. */
const LEVEL_FILL: Record<number, string> = { 1: "bg-navy-100 font-semibold text-navy-900", 2: "bg-navy-300 font-semibold text-navy-950", 3: "bg-navy-600 font-semibold text-white" };

const pct = (f: number | null) => (f === null ? "—" : `${Math.round(f * 1000) / 10}%`);

export function OutcomesTab({ offering: off, reloadOffering, goTo }: TabProps) {
  const toast = useToast();
  const confirm = useConfirm();
  const cos = useApi<CO[]>(`/offerings/${off.id}/cos`);
  const matrix = useApi<Matrix>(`/offerings/${off.id}/matrix`);
  const runs = useApi<RunSummary[]>(`/offerings/${off.id}/runs`);
  const latest = runs.data?.[0];
  const run = useApi<RunDetail>(latest ? `/runs/${latest.id}` : null);
  const [edit, setEdit] = useState<CO | "new" | null>(null);
  const syllabusTotal = (cos.data ?? []).reduce((a, c) => a + (c.syllabus_weight ?? 0), 0);

  return (
    <div className="space-y-4">
      <Card title="Course outcomes" subtitle="Targets: “% of students to attain” (Course Achievable Matrix). Threshold: minimum CO score for a student to attain the CO (blank = configuration default)."
        actions={off.can_edit && <Button size="sm" icon={<Plus className="h-3.5 w-3.5" />} onClick={() => setEdit("new")}>Add CO</Button>}>
        {cos.loading && !cos.data ? <Spinner /> : !cos.data?.length ? (
          <EmptyState title="No course outcomes yet" action={off.can_edit && <Button onClick={() => setEdit("new")}>Add the first CO</Button>}>
            Course outcomes are required before assessments can be mapped and attainment calculated.
          </EmptyState>
        ) : (
          <>
            {syllabusTotal > 0 && Math.abs(syllabusTotal - 1) > 0.011 && <Alert tone="warning" className="mb-3">“% in syllabus” adds up to {pct(syllabusTotal)}, not 100%.</Alert>}
            <div className="overflow-x-auto rounded-md border border-slate-200">
              <table className="table-base">
                <thead><tr><th className="th">CO</th><th className="th">Description</th><th className="th text-right">% in syllabus</th><th className="th text-right">Student threshold</th><th className="th text-right">Target</th><th className="th text-right">Adjusted target</th><th className="th text-right">CIE maximum</th><th className="th" /></tr></thead>
                <tbody className="divide-y divide-slate-100">
                  {cos.data.map((c) => (
                    <tr key={c.id}>
                      <td className="td font-semibold text-navy-700">{c.code}</td>
                      <td className="td min-w-[280px] whitespace-normal">{c.description}</td>
                      <td className="td text-right">{pct(c.syllabus_weight)}</td>
                      <td className="td text-right">{c.student_threshold ?? <span className="text-slate-400">default</span>}</td>
                      <td className="td text-right">{pct(c.target_fraction)}</td>
                      <td className="td text-right">{pct(c.adjusted_target_fraction)}</td>
                      <td className="td text-right">{c.cie_max_marks ?? <span className="text-slate-500">sum of papers</span>}</td>
                      <td className="td">{off.can_edit && <div className="flex justify-end gap-1">
                        <Button size="sm" variant="ghost" aria-label={`Edit ${c.code}`} icon={<Pencil className="h-3.5 w-3.5" />} onClick={() => setEdit(c)} />
                        <Button size="sm" variant="ghost" aria-label={`Delete ${c.code}`} icon={<Trash2 className="h-3.5 w-3.5" />} onClick={() => confirm.ask({
                          title: `Delete ${c.code}?`, tone: "danger", confirmLabel: "Delete",
                          message: "Question mappings, SEE scores, CES item mappings and CO–PO mappings for this CO will also be removed. This cannot be undone.",
                          onConfirm: async () => { try { await api.delete(`/cos/${c.id}`); toast.success(`${c.code} deleted`); cos.reload(); matrix.reload(); reloadOffering(); } catch (e) { toast.fromError(e); } } })} />
                      </div>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </Card>
      {matrix.data && <MatrixEditor key={JSON.stringify(matrix.data.cells)} matrix={matrix.data} editable={off.can_edit} offeringId={off.id} onSaved={matrix.reload} />}
      {run.data && (
        <section aria-label="Attainment graphs">
          <div className="mb-3 mt-6 flex flex-wrap items-end justify-between gap-2">
            <div>
              <h2 className="text-lg font-semibold text-slate-900">Attainment graphs</h2>
              <p className="text-sm text-slate-600">From the calculation of {fmt.date(run.data.created_at)}. Changes made above count after the next calculation.</p>
            </div>
            <Button size="sm" variant="secondary" onClick={() => goTo("attainment")}>Open attainment</Button>
          </div>
          <RunGraphs run={run.data} />
        </section>
      )}
      {confirm.dialog}
      {edit && <CoDialog offeringId={off.id} co={edit === "new" ? null : edit} nextCode={`CO${(cos.data?.length ?? 0) + 1}`}
        onClose={() => setEdit(null)} onSaved={() => { cos.reload(); matrix.reload(); reloadOffering(); }} />}
    </div>
  );
}

function CoDialog({ offeringId, co, nextCode, onClose, onSaved }: { offeringId: number; co: CO | null; nextCode: string; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const toPct = (f: number | null | undefined) => (f === null || f === undefined ? "" : String(Math.round(f * 1000) / 10));
  const [f, setF] = useState({
    code: co?.code ?? nextCode, description: co?.description ?? "", syllabus: toPct(co?.syllabus_weight), threshold: co?.student_threshold?.toString() ?? "",
    target: toPct(co?.target_fraction), adjusted: toPct(co?.adjusted_target_fraction), cieMax: co?.cie_max_marks?.toString() ?? "",
  });
  const [err, setErr] = useState<ApiErrorInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const num = (s: string) => (s.trim() === "" ? null : Number(s));
  const rangeErr = (s: string) => (s.trim() !== "" && (isNaN(Number(s)) || Number(s) < 0 || Number(s) > 100) ? "0–100" : null);
  const errors = { code: /^CO\d{1,2}$/.test(f.code) ? null : "Format CO1, CO2…", description: f.description.trim().length >= 3 ? null : "Required",
    syllabus: rangeErr(f.syllabus), threshold: rangeErr(f.threshold), target: rangeErr(f.target), adjusted: rangeErr(f.adjusted), cieMax: f.cieMax.trim() !== "" && !(Number(f.cieMax) > 0) ? "Must be above 0" : null };
  const invalid = Object.values(errors).some(Boolean);
  const save = async () => {
    setBusy(true); setErr(null);
    const body = { description: f.description.trim(), syllabus_weight: num(f.syllabus) === null ? null : num(f.syllabus)! / 100,
      student_threshold: num(f.threshold), target_fraction: num(f.target) === null ? null : num(f.target)! / 100,
      adjusted_target_fraction: num(f.adjusted) === null ? null : num(f.adjusted)! / 100, cie_max_marks: num(f.cieMax) };
    try {
      if (co) await api.patch(`/cos/${co.id}`, body);
      else await api.post(`/offerings/${offeringId}/cos`, { ...body, code: f.code, order: Number(f.code.slice(2)) });
      toast.success(co ? `${co.code} updated` : `${f.code} added`); onSaved(); onClose();
    } catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  return (
    <Modal open onClose={onClose} title={co ? `Edit ${co.code}` : "Add course outcome"} footer={<>
      <Button variant="secondary" onClick={onClose}>Cancel</Button><Button onClick={save} loading={busy} disabled={invalid}>Save</Button>
    </>}>
      {err && <div className="mb-3"><ErrorList message={err.message} errors={err.errors} /></div>}
      <div className="grid gap-3 sm:grid-cols-2">
        <TextInput label="Code" value={f.code} disabled={!!co} onChange={(e) => setF({ ...f, code: e.target.value.toUpperCase() })} error={errors.code} />
        <TextInput label="% in syllabus" inputMode="decimal" value={f.syllabus} onChange={(e) => setF({ ...f, syllabus: e.target.value })} error={errors.syllabus} />
        <TextArea className="sm:col-span-2" label="Description" rows={3} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} error={errors.description} />
        <TextInput label="Student threshold (CO score)" inputMode="decimal" value={f.threshold} onChange={(e) => setF({ ...f, threshold: e.target.value })} error={errors.threshold} hint="Blank uses the configuration default" />
        <TextInput label="Target: % of students to attain" inputMode="decimal" value={f.target} onChange={(e) => setF({ ...f, target: e.target.value })} error={errors.target} />
        <TextInput label="Adjusted target % (optional)" inputMode="decimal" value={f.adjusted} onChange={(e) => setF({ ...f, adjusted: e.target.value })} error={errors.adjusted} hint="Used only if the configuration's target basis is 'adjusted'" />
        <TextInput label="CIE maximum marks (optional)" inputMode="decimal" value={f.cieMax} onChange={(e) => setF({ ...f, cieMax: e.target.value })} error={errors.cieMax} hint="Blank adds up the papers that count" />
      </div>
    </Modal>
  );
}

function MatrixEditor({ matrix, editable, offeringId, onSaved }: { matrix: Matrix; editable: boolean; offeringId: number; onSaved: () => void }) {
  const toast = useToast();
  const initial = useMemo(() => Object.fromEntries(matrix.cells.map((c) => [`${c.co_id}:${c.po_id}`, c.level])), [matrix]);
  const [cells, setCells] = useState<Record<string, number | null>>(initial);
  const [busy, setBusy] = useState(false);
  useEffect(() => setCells(initial), [initial]);
  const dirty = Object.keys({ ...initial, ...cells }).filter((k) => (initial[k] ?? null) !== (cells[k] ?? null));
  const save = async () => {
    setBusy(true);
    try {
      await api.put(`/offerings/${offeringId}/matrix`, { cells: dirty.map((k) => { const [co, po] = k.split(":").map(Number); return { co_id: co, po_id: po, level: cells[k] ?? null }; }) });
      toast.success("CO–PO matrix saved", `${dirty.length} cells changed`); onSaved();
    } catch (e) { toast.fromError(e); } finally { setBusy(false); }
  };
  return (
    <Card title="CO–PO articulation matrix" subtitle={`Allowed levels ${matrix.allowed_levels.join(", ")} (from ${matrix.config_label}). Blank = not mapped.`}
      actions={editable && <>
        <Button size="sm" variant="secondary" disabled={!dirty.length} onClick={() => setCells(initial)} icon={<Undo2 className="h-3.5 w-3.5" />}>Discard</Button>
        <Button size="sm" disabled={!dirty.length} loading={busy} onClick={save} icon={<Save className="h-3.5 w-3.5" />}>Save {dirty.length ? `(${dirty.length})` : ""}</Button>
      </>}>
      {matrix.warnings.length > 0 && <Alert tone="warning" className="mb-3">{matrix.warnings.join(" · ")}</Alert>}
      {!matrix.cos.length || !matrix.pos.length ? <EmptyState title="Matrix unavailable">Define course outcomes here and program outcomes (Academic setup) first.</EmptyState> : (
        <div className="overflow-x-auto rounded-md border border-slate-200">
          <table className="table-base">
            <thead><tr><th className="th sticky left-0">CO \ PO</th>{matrix.pos.map((p) => <th key={p.id} className="th text-center" title={p.title}>{p.code}</th>)}</tr></thead>
            <tbody className="divide-y divide-slate-100">
              {matrix.cos.map((c) => (
                <tr key={c.id}>
                  <th scope="row" className="td sticky left-0 bg-white text-left font-semibold text-navy-700" title={c.description}>{c.code}</th>
                  {matrix.pos.map((p) => {
                    const k = `${c.id}:${p.id}`;
                    const v = cells[k] ?? null;
                    const changed = (initial[k] ?? null) !== v;
                    return (
                      <td key={p.id} className={cx("px-1 py-1 text-center", changed && "bg-amber-50")}>
                        {editable ? (
                          <select aria-label={`${c.code} to ${p.code} level`} className={cx("rounded border border-slate-200 px-1 py-1 text-center text-sm", v ? LEVEL_FILL[v] ?? "font-semibold" : "bg-white")}
                            value={v ?? ""} onChange={(e) => setCells({ ...cells, [k]: e.target.value ? Number(e.target.value) : null })}>
                            <option value="">–</option>{matrix.allowed_levels.map((l) => <option key={l} value={l}>{l}</option>)}
                          </select>
                        ) : <span className={cx("inline-block min-w-[2rem] rounded px-2 py-1", v ? LEVEL_FILL[v] ?? "font-semibold" : "text-slate-400")}>{v ?? "–"}</span>}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
