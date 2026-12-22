import { Save, Send, Undo2, Upload } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { api, apiError, type ApiErrorInfo } from "@/api/client";
import type { Assessment, MarksRow } from "@/api/types";
import { ImportWizard } from "@/components/ImportWizard";
import { Alert, Badge, Button, Card, EmptyState, ErrorList, SelectInput, Spinner, cx } from "@/components/ui";
import { useConfirm } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import { useApi } from "@/lib/useApi";
import type { TabProps } from "./OfferingPage";

type Att = "present" | "absent" | "exempt";
interface Draft { marks: Record<string, string>; attendance: Att }

export function MarksTab({ offering: off, goTo, assessmentId }: TabProps & { assessmentId: string | null }) {
  const list = useApi<Assessment[]>(`/offerings/${off.id}/assessments`);
  const usable = (list.data ?? []).filter((a) => a.questions.length);
  const selected = assessmentId ?? (usable[0] ? String(usable[0].id) : null);
  if (list.loading && !list.data) return <Spinner />;
  if (!usable.length) return <EmptyState title="No assessment with questions yet" action={<Button onClick={() => goTo("assessments")}>Configure assessments</Button>}>Configure an assessment's question paper before entering marks.</EmptyState>;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <SelectInput label="Assessment" className="w-72" value={selected ?? ""} onChange={(e) => goTo("marks", { assessment: e.target.value })}>
          {usable.map((a) => <option key={a.id} value={a.id}>{a.component} · {a.name} ({a.status})</option>)}
        </SelectInput>
      </div>
      {selected && <MarksGrid key={selected} assessmentId={Number(selected)} canEdit={off.can_edit} offeringId={off.id} onChanged={list.reload} />}
    </div>
  );
}

function MarksGrid({ assessmentId, canEdit, offeringId, onChanged }: { assessmentId: number; canEdit: boolean; offeringId: number; onChanged: () => void }) {
  const toast = useToast();
  const confirm = useConfirm();
  const { data, loading, error, reload } = useApi<{ assessment: Assessment; rows: MarksRow[] }>(`/assessments/${assessmentId}/marks`);
  const [drafts, setDrafts] = useState<Record<number, Draft>>({});
  const [busy, setBusy] = useState(false);
  const [saveErr, setSaveErr] = useState<ApiErrorInfo | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [filter, setFilter] = useState("");
  const gridRef = useRef<HTMLTableElement>(null);

  const original = useMemo(() => {
    const o: Record<number, Draft> = {};
    for (const r of data?.rows ?? []) o[r.student_id] = { attendance: r.attendance, marks: Object.fromEntries(Object.entries(r.marks).map(([q, v]) => [q, v === null ? "" : String(v)])) };
    return o;
  }, [data]);
  useEffect(() => setDrafts(original), [original]);

  if (loading && !data) return <Spinner />;
  if (error) return <Alert tone="error">{error.message}</Alert>;
  if (!data) return null;
  const a = data.assessment;
  const editable = canEdit && a.status === "draft";
  const qs = a.questions;

  const cellErr = (q: { max_marks: number }, v: string) => {
    if (v.trim() === "") return null;
    const n = Number(v);
    if (isNaN(n)) return "Not a number";
    if (n < 0 || n > q.max_marks) return `0–${q.max_marks}`;
    return null;
  };
  const changedStudents = Object.keys(drafts).map(Number).filter((sid) => JSON.stringify(drafts[sid]) !== JSON.stringify(original[sid]));
  const invalidCount = Object.entries(drafts).reduce((n, [, d]) => n + (d.attendance === "present" ? qs.filter((q) => cellErr(q, d.marks[String(q.id)] ?? "")).length : 0), 0);
  const missingCount = (data.rows ?? []).filter((r) => drafts[r.student_id]?.attendance === "present" && r.eligibility !== "withdrawn"
    && qs.some((q) => (drafts[r.student_id]?.marks[String(q.id)] ?? "").trim() === "")).length;

  const setMark = (sid: number, qid: number, v: string) => setDrafts((d) => ({ ...d, [sid]: { ...d[sid], marks: { ...d[sid].marks, [qid]: v } } }));
  const setAtt = (sid: number, v: Att) => setDrafts((d) => ({ ...d, [sid]: { ...d[sid], attendance: v } }));

  const save = async () => {
    setBusy(true); setSaveErr(null);
    const marks: { student_id: number; question_id: number; marks: number | null }[] = [];
    const attendance: { student_id: number; status: Att }[] = [];
    for (const sid of changedStudents) {
      const d = drafts[sid], o = original[sid];
      if (d.attendance !== o.attendance) attendance.push({ student_id: sid, status: d.attendance });
      for (const q of qs) {
        const k = String(q.id);
        if ((d.marks[k] ?? "") !== (o.marks[k] ?? "")) marks.push({ student_id: sid, question_id: q.id, marks: d.marks[k]?.trim() === "" ? null : Number(d.marks[k]) });
      }
    }
    try {
      await api.put(`/assessments/${a.id}/marks`, { marks, attendance });
      toast.success("Marks saved", `${changedStudents.length} students updated`);
      await reload(); onChanged();
    } catch (e) { setSaveErr(apiError(e)); } finally { setBusy(false); }
  };

  const submit = () => confirm.ask({
    title: `Submit ${a.name}?`, confirmLabel: "Submit",
    message: missingCount ? `${missingCount} present students still have blank marks; submission will be refused until they are entered or the students are marked absent/exempt.`
      : "Marks will be finalised and used in attainment calculations. Only an administrator can reopen a submitted assessment.",
    onConfirm: async () => { try { await api.post(`/assessments/${a.id}/submit`); toast.success(`${a.name} submitted`); await reload(); onChanged(); } catch (e) { setSaveErr(apiError(e)); } },
  });

  // Paste a block copied from Excel starting at the focused cell.
  const onPaste = (e: React.ClipboardEvent, rowIdx: number, colIdx: number, rows: MarksRow[]) => {
    const text = e.clipboardData.getData("text");
    if (!text.includes("\t") && !text.includes("\n")) return;
    e.preventDefault();
    const lines = text.replace(/\r/g, "").split("\n").filter((l, i, arr) => l !== "" || i < arr.length - 1);
    setDrafts((d) => {
      const n = { ...d };
      lines.forEach((line, i) => {
        const r = rows[rowIdx + i];
        if (!r) return;
        line.split("\t").forEach((cell, j) => {
          const q = qs[colIdx + j];
          if (!q) return;
          const v = cell.trim();
          if (/^(ab|a|absent)$/i.test(v)) { n[r.student_id] = { ...n[r.student_id], attendance: "absent" }; return; }
          n[r.student_id] = { ...n[r.student_id], marks: { ...n[r.student_id].marks, [q.id]: v } };
        });
      });
      return n;
    });
    toast.info("Pasted from clipboard", `${lines.length} rows — review and save`);
  };
  const move = (e: React.KeyboardEvent<HTMLInputElement>, r: number, c: number) => {
    const map: Record<string, [number, number]> = { Enter: [1, 0], ArrowDown: [1, 0], ArrowUp: [-1, 0] };
    if (e.key === "ArrowRight" && (e.currentTarget.selectionStart ?? 0) >= e.currentTarget.value.length) map.ArrowRight = [0, 1];
    if (e.key === "ArrowLeft" && (e.currentTarget.selectionStart ?? 0) === 0) map.ArrowLeft = [0, -1];
    const d = map[e.key];
    if (!d) return;
    e.preventDefault();
    gridRef.current?.querySelector<HTMLInputElement>(`input[data-cell="${r + d[0]}:${c + d[1]}"]`)?.focus();
  };

  const rows = data.rows.filter((r) => !filter || r.usn.toLowerCase().includes(filter.toLowerCase()) || r.name.toLowerCase().includes(filter.toLowerCase()));
  return (
    <Card title={<span className="flex items-center gap-2">{a.name} <Badge tone={a.status === "submitted" ? "green" : "amber"}>{a.status}</Badge></span>}
      subtitle={editable ? "Type or paste marks (Excel block paste supported). Blank = not entered (never treated as zero). Use the attendance column for absent (AB) or approved exemptions." : "Read-only: submitted assessments must be reopened by an administrator to change marks."}
      actions={<>
        {editable && <Button size="sm" variant="secondary" icon={<Upload className="h-3.5 w-3.5" />} onClick={() => setImportOpen(true)}>Import from Excel</Button>}
        {editable && <Button size="sm" variant="secondary" icon={<Undo2 className="h-3.5 w-3.5" />} disabled={!changedStudents.length} onClick={() => setDrafts(original)}>Discard</Button>}
        {editable && <Button size="sm" icon={<Save className="h-3.5 w-3.5" />} loading={busy} disabled={!changedStudents.length || invalidCount > 0} onClick={save}>Save{changedStudents.length ? ` (${changedStudents.length})` : ""}</Button>}
        {editable && <Button size="sm" variant="success" icon={<Send className="h-3.5 w-3.5" />} disabled={changedStudents.length > 0} onClick={submit}>Submit</Button>}
      </>}>
      {a.validation.length > 0 && <Alert tone="warning" className="mb-3">{a.validation.join(" · ")}</Alert>}
      {saveErr && <div className="mb-3"><ErrorList message={saveErr.message} errors={saveErr.errors} /></div>}
      <div className="mb-3 flex flex-wrap items-center gap-3 text-xs text-slate-600">
        <input aria-label="Filter students" className="input h-8 w-56 py-1 text-xs" placeholder="Filter by USN or name…" value={filter} onChange={(e) => setFilter(e.target.value)} />
        {invalidCount > 0 && <Badge tone="red">{invalidCount} invalid cells</Badge>}
        <Badge tone={missingCount ? "amber" : "green"}>{missingCount} students with blank marks</Badge>
        {changedStudents.length > 0 && <Badge tone="blue">{changedStudents.length} unsaved</Badge>}
      </div>
      <div className="max-h-[60vh] overflow-auto rounded-md border border-slate-200">
        <table ref={gridRef} className="table-base">
          <thead className="sticky top-0 z-10">
            <tr>
              <th className="th sticky left-0 z-20">USN</th><th className="th">Name</th><th className="th">Attendance</th>
              {qs.map((q) => <th key={q.id} className="th text-center normal-case">{/^\d/.test(q.label) ? `Q${q.label}` : q.label}<div className="text-[10px] font-normal normal-case text-slate-500">/{q.max_marks} · {q.co_codes.join(",")}</div></th>)}
              <th className="th text-right">Total /{a.max_marks}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.map((r, ri) => {
              const d = drafts[r.student_id];
              if (!d) return null;
              const present = d.attendance === "present";
              const total = qs.reduce((s, q) => s + (Number(d.marks[String(q.id)]) || 0), 0);
              return (
                <tr key={r.student_id} className={cx(!present && "bg-slate-50", JSON.stringify(d) !== JSON.stringify(original[r.student_id]) && "bg-amber-50/40")}>
                  <td className="td sticky left-0 bg-inherit font-mono text-xs">{r.usn}</td>
                  <td className="td">{r.name}{r.eligibility !== "eligible" && <Badge tone="amber" className="ml-1">{r.eligibility}</Badge>}</td>
                  <td className="px-2 py-1">
                    <select aria-label={`Attendance of ${r.usn}`} disabled={!editable} className="rounded border border-slate-200 bg-white px-1 py-1 text-xs" value={d.attendance} onChange={(e) => setAtt(r.student_id, e.target.value as Att)}>
                      <option value="present">Present</option><option value="absent">Absent (AB)</option><option value="exempt">Exempt</option>
                    </select>
                  </td>
                  {qs.map((q, ci) => {
                    const v = d.marks[String(q.id)] ?? "";
                    const err = present ? cellErr(q, v) : null;
                    return (
                      <td key={q.id} className="px-1 py-1 text-center">
                        {present ? (
                          <input data-cell={`${ri}:${ci}`} aria-label={`${r.usn} Q${q.label}`} aria-invalid={!!err} title={err ?? undefined} disabled={!editable}
                            className={cx("w-14 rounded border px-1.5 py-1 text-center text-sm tabular-nums focus:outline-none focus:ring-2", err ? "border-red-400 bg-red-50 focus:ring-red-300" : v === "" ? "border-amber-200 bg-amber-50/40 focus:ring-navy-300" : "border-slate-200 focus:ring-navy-300")}
                            value={v} inputMode="decimal" onChange={(e) => setMark(r.student_id, q.id, e.target.value)}
                            onKeyDown={(e) => move(e, ri, ci)} onPaste={(e) => onPaste(e, ri, ci, rows)} />
                        ) : <span className="text-xs text-slate-400">{d.attendance === "absent" ? "AB" : "EX"}</span>}
                      </td>
                    );
                  })}
                  <td className="td text-right font-medium tabular-nums">{present ? total : "—"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {confirm.dialog}
      <ImportWizard open={importOpen} onClose={() => setImportOpen(false)} kind="assessment_marks" assessmentId={a.id} offeringId={offeringId}
        title={`Import marks: ${a.name}`}
        help={<>Upload a sheet with a <b>USN</b> column and one column per question label ({qs.map((q) => q.label).join(", ")}). Optional rows with CO mapping / maximum marks under the header are checked against this configuration. “AB” marks a student absent; blank cells stay blank.</>}
        onCommitted={() => { void reload(); onChanged(); }} />
    </Card>
  );
}
