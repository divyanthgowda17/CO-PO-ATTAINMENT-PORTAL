import { Save, Undo2, Upload } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { api, apiError, type ApiErrorInfo } from "@/api/client";
import { ImportWizard } from "@/components/ImportWizard";
import { Alert, Button, Card, EmptyState, ErrorList, SelectInput, Spinner, cx } from "@/components/ui";
import { useToast } from "@/components/ui/Toast";
import { useApi } from "@/lib/useApi";
import type { TabProps } from "./OfferingPage";

interface SeeData {
  see_mode: string; cos: { id: number; code: string }[]; warnings: string[]; co_averages: Record<string, number | null>;
  rows: { student_id: number; usn: string; name: string; eligibility: string; values: Record<string, { percent: number | null; status: string } | null> }[];
}

const toText = (v: { percent: number | null; status: string } | null) => (!v ? "" : v.status === "absent" ? "AB" : v.status === "exempt" ? "EX" : v.percent === null ? "" : String(v.percent));

export function SeeTab({ offering: off, goTo }: TabProps) {
  const toast = useToast();
  const { data, loading, error, reload } = useApi<SeeData>(`/offerings/${off.id}/see`);
  const [open, setOpen] = useState(false);
  const [scale, setScale] = useState("auto");
  const [cells, setCells] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<ApiErrorInfo | null>(null);
  const original = useMemo(() => {
    const o: Record<string, string> = {};
    for (const r of data?.rows ?? []) for (const c of data!.cos) o[`${r.student_id}:${c.id}`] = toText(r.values[c.code]);
    return o;
  }, [data]);
  useEffect(() => setCells(original), [original]);

  if (off.see_mode === "question_wise") {
    return (
      <EmptyState title="SEE is recorded question-wise for this offering" action={<Button onClick={() => goTo("assessments")}>Open SEE paper under Assessments</Button>}>
        Add a SEE question paper (component SEE) with question-to-CO mapping, then enter or import question marks. CO-wise SEE values are derived by the engine.
      </EmptyState>
    );
  }
  if (loading && !data) return <Spinner />;
  if (error) return <Alert tone="error">{error.message}</Alert>;
  if (!data) return null;

  const cellErr = (v: string) => {
    const t = v.trim().toUpperCase();
    if (t === "" || t === "AB" || t === "EX") return null;
    const n = Number(t);
    return isNaN(n) || n < 0 || n > 100 ? "0–100, AB or EX" : null;
  };
  const dirty = Object.keys(cells).filter((k) => cells[k] !== original[k]);
  const invalid = dirty.filter((k) => cellErr(cells[k])).length;
  const save = async () => {
    setBusy(true); setErr(null);
    const entries = dirty.map((k) => {
      const [sid, coid] = k.split(":").map(Number);
      const t = cells[k].trim().toUpperCase();
      return t === "AB" ? { student_id: sid, co_id: coid, status: "absent", percent: null }
        : t === "EX" ? { student_id: sid, co_id: coid, status: "exempt", percent: null }
        : { student_id: sid, co_id: coid, status: "present", percent: t === "" ? null : Number(t) };
    });
    try { await api.put(`/offerings/${off.id}/see`, { entries }); toast.success("SEE scores saved"); await reload(); }
    catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };

  return (
    <div className="space-y-4">
      <Alert tone="info" title="CO-wise SEE data required">
        SEE contributes to CO attainment only when results are available per CO (or per question with a CO mapping). A file containing only total SEE marks is rejected: total marks are never split across COs arbitrarily.
      </Alert>
      {data.warnings.map((w) => <Alert key={w} tone="warning">{w}</Alert>)}
      {err && <ErrorList message={err.message} errors={err.errors} />}
      <Card title="SEE CO-wise scores (%)" subtitle="Enter 0–100, AB for absent, EX for exempt. Blank = not available (student reported incomplete)."
        actions={off.can_edit && <>
          <Button size="sm" variant="secondary" icon={<Upload className="h-3.5 w-3.5" />} onClick={() => setOpen(true)}>Upload SEE file</Button>
          <Button size="sm" variant="secondary" icon={<Undo2 className="h-3.5 w-3.5" />} disabled={!dirty.length} onClick={() => setCells(original)}>Discard</Button>
          <Button size="sm" icon={<Save className="h-3.5 w-3.5" />} loading={busy} disabled={!dirty.length || invalid > 0} onClick={save}>Save{dirty.length ? ` (${dirty.length})` : ""}</Button>
        </>}>
        {!data.cos.length ? <EmptyState title="Define course outcomes first" /> : (
          <div className="max-h-[60vh] overflow-auto rounded-md border border-slate-200">
            <table className="table-base">
              <thead className="sticky top-0"><tr><th className="th">USN</th><th className="th">Name</th>
                {data.cos.map((c) => <th key={c.id} className="th text-center">{c.code}<div className="text-[10px] font-normal normal-case">avg {data.co_averages[c.code] ?? "—"}</div></th>)}</tr></thead>
              <tbody className="divide-y divide-slate-100">
                {data.rows.map((r) => (
                  <tr key={r.student_id}>
                    <td className="td font-mono text-xs">{r.usn}</td><td className="td">{r.name}</td>
                    {data.cos.map((c) => {
                      const k = `${r.student_id}:${c.id}`;
                      const v = cells[k] ?? "";
                      const e = cellErr(v);
                      return (
                        <td key={c.id} className="px-1 py-1 text-center">
                          <input aria-label={`${r.usn} ${c.code} SEE`} disabled={!off.can_edit} title={e ?? undefined} aria-invalid={!!e} value={v}
                            onChange={(ev) => setCells({ ...cells, [k]: ev.target.value })}
                            className={cx("w-16 rounded border px-1.5 py-1 text-center text-sm", e ? "border-red-400 bg-red-50" : v === "" ? "border-amber-200 bg-amber-50/40" : v !== original[k] ? "border-navy-300 bg-navy-50" : "border-slate-200")} />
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
      <ImportWizard open={open} onClose={() => setOpen(false)} kind="see_co" offeringId={off.id} title="Upload SEE CO-wise results" options={{ scale }}
        optionsForm={<SelectInput label="Value scale" value={scale} onChange={(e) => setScale(e.target.value)} hint="Auto-detect decides by the clear majority of values and refuses to guess when the file is mixed.">
          <option value="auto">Auto-detect</option><option value="fraction">Fractions 0–1 (e.g. 0.83)</option><option value="percent">Percentages 0–100</option>
        </SelectInput>}
        help={<>Expected columns: <b>USN</b> and one column per CO (<code>CO1</code>, <code>CO2</code>…). Extra columns (Sno, SIN, name) are ignored; a “Total percentage” row is reported and skipped.</>}
        onCommitted={() => void reload()} />
    </div>
  );
}
