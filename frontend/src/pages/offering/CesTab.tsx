import { Plus, Save, Trash2, Upload } from "lucide-react";
import { useEffect, useState } from "react";
import { api, apiError, type ApiErrorInfo } from "@/api/client";
import { ImportWizard } from "@/components/ImportWizard";
import { Alert, Badge, Button, Card, EmptyState, ErrorList, Spinner, TextInput, cx } from "@/components/ui";
import { DataTable } from "@/components/ui/DataTable";
import { useToast } from "@/components/ui/Toast";
import { useApi } from "@/lib/useApi";
import type { TabProps } from "./OfferingPage";

interface CesData {
  survey: { id: number; title: string; scale_min: number; scale_max: number; scale_labels: string | null } | null;
  items: { id: number; number: number; text: string; co_ids: number[]; co_codes: string[]; responses: number; mean: number | null; distribution: Record<string, number> }[];
  rows: { student_id: number; usn: string; name: string; values: Record<string, number | null>; answered: number; status: string }[];
  summary: { students: number; respondents: number; non_respondents?: string[] };
  warnings: string[]; cos: { id: number; code: string }[];
}
interface ItemDraft { number: number; text: string; co_ids: number[] }

export function CesTab({ offering: off }: TabProps) {
  const toast = useToast();
  const { data, loading, error, reload } = useApi<CesData>(`/offerings/${off.id}/ces`);
  const [open, setOpen] = useState(false);
  const [cfg, setCfg] = useState({ title: "Course End Survey", min: "1", max: "3", labels: "" });
  const [items, setItems] = useState<ItemDraft[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<ApiErrorInfo | null>(null);

  useEffect(() => {
    if (!data) return;
    setCfg({ title: data.survey?.title ?? "Course End Survey", min: String(data.survey?.scale_min ?? 1), max: String(data.survey?.scale_max ?? 3), labels: data.survey?.scale_labels ?? "" });
    setItems(data.items.map((i) => ({ number: i.number, text: i.text, co_ids: i.co_ids })));
  }, [data]);

  if (loading && !data) return <Spinner />;
  if (error) return <Alert tone="error">{error.message}</Alert>;
  if (!data) return null;
  const scaleErr = Number(cfg.max) <= Number(cfg.min) || isNaN(Number(cfg.min)) || isNaN(Number(cfg.max)) ? "Max must be greater than min" : null;
  const save = async () => {
    setBusy(true); setErr(null);
    try {
      await api.put(`/offerings/${off.id}/ces`, { title: cfg.title, scale_min: Number(cfg.min), scale_max: Number(cfg.max), scale_labels: cfg.labels || null, items });
      toast.success("Survey configuration saved"); await reload();
    } catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  const respRate = data.summary.students ? Math.round((data.summary.respondents / data.summary.students) * 100) : 0;

  return (
    <div className="space-y-4">
      {data.warnings.map((w) => <Alert key={w} tone="warning">{w}</Alert>)}
      {err && <ErrorList message={err.message} errors={err.errors} />}
      <div className="grid gap-4 xl:grid-cols-3">
        <Card title="Survey configuration" subtitle="Response scale and the approved calculation method are configurable; the CES conversion is set in the calculation rules."
          actions={off.can_edit && <Button size="sm" icon={<Save className="h-3.5 w-3.5" />} loading={busy} disabled={!!scaleErr} onClick={save}>Save</Button>}>
          <div className="space-y-3">
            <TextInput label="Title" value={cfg.title} disabled={!off.can_edit} onChange={(e) => setCfg({ ...cfg, title: e.target.value })} />
            <div className="grid grid-cols-2 gap-3">
              <TextInput label="Scale minimum" inputMode="decimal" value={cfg.min} disabled={!off.can_edit} onChange={(e) => setCfg({ ...cfg, min: e.target.value })} />
              <TextInput label="Scale maximum" inputMode="decimal" value={cfg.max} disabled={!off.can_edit} onChange={(e) => setCfg({ ...cfg, max: e.target.value })} error={scaleErr} />
            </div>
            <TextInput label="Scale labels" placeholder="1 = Low, 2 = Medium, 3 = High" value={cfg.labels} disabled={!off.can_edit} onChange={(e) => setCfg({ ...cfg, labels: e.target.value })} />
            <div className="rounded-md bg-slate-50 p-3 text-sm">
              <p><b>{data.summary.respondents}</b> of {data.summary.students} enrolled students responded ({respRate}%).</p>
              {off.course_type === "elective" && <p className="mt-1 text-xs text-slate-500">Elective: responses from students not registered for this elective are rejected at import.</p>}
            </div>
            {off.can_edit && <Button className="w-full" variant="secondary" icon={<Upload className="h-4 w-4" />} onClick={() => setOpen(true)}>Upload survey responses</Button>}
          </div>
        </Card>

        <Card className="xl:col-span-2" title="Survey items and CO mapping" subtitle="Each item contributes to the COs it is mapped to (mean response, converted by the configured method)."
          actions={off.can_edit && <Button size="sm" variant="secondary" icon={<Plus className="h-3.5 w-3.5" />} onClick={() => setItems([...items, { number: (items.at(-1)?.number ?? 0) + 1, text: "", co_ids: [] }])}>Add item</Button>}>
          {!items.length ? <EmptyState title="No survey items">Upload a survey response file (items are created from its question columns) or add items manually.</EmptyState> : (
            <div className="space-y-3">
              {items.map((it, i) => {
                const stats = data.items.find((x) => x.number === it.number);
                return (
                  <div key={i} className={cx("rounded-md border p-3", it.co_ids.length ? "border-slate-200" : "border-amber-300 bg-amber-50/30")}>
                    <div className="flex items-start gap-2">
                      <span className="mt-2 text-sm font-semibold text-slate-500">#{it.number}</span>
                      <textarea aria-label={`Item ${it.number} text`} className="input flex-1" rows={2} disabled={!off.can_edit} value={it.text}
                        onChange={(e) => setItems(items.map((x, j) => (j === i ? { ...x, text: e.target.value } : x)))} />
                      {off.can_edit && <Button size="sm" variant="ghost" aria-label={`Remove item ${it.number}`} icon={<Trash2 className="h-3.5 w-3.5" />} onClick={() => setItems(items.filter((_, j) => j !== i))} />}
                    </div>
                    <div className="mt-2 flex flex-wrap items-center gap-1.5 pl-7">
                      {data.cos.map((c) => (
                        <label key={c.id} className={cx("inline-flex cursor-pointer items-center gap-1 rounded border px-2 py-0.5 text-xs", it.co_ids.includes(c.id) ? "border-navy-400 bg-navy-50 text-navy-800" : "border-slate-200 text-slate-600")}>
                          <input type="checkbox" className="h-3 w-3" disabled={!off.can_edit} checked={it.co_ids.includes(c.id)}
                            onChange={() => setItems(items.map((x, j) => (j === i ? { ...x, co_ids: x.co_ids.includes(c.id) ? x.co_ids.filter((y) => y !== c.id) : [...x.co_ids, c.id] } : x)))} />{c.code}
                        </label>
                      ))}
                      {stats && <span className="ml-auto text-xs text-slate-500">{stats.responses} responses · mean {stats.mean ?? "—"} · {Object.entries(stats.distribution).map(([k, v]) => `${k}:${v}`).join("  ")}</span>}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </Card>
      </div>

      <Card title="Responses" subtitle="Non-respondents are handled by the configured non-respondent policy (never silently zero).">
        <DataTable rows={data.rows} rowKey={(r) => r.student_id} dense pageSize={20} columns={[
          { key: "usn", header: "USN", render: (r) => <span className="font-mono text-xs">{r.usn}</span> },
          { key: "name", header: "Name" },
          ...data.items.map((i) => ({ key: `i${i.number}`, header: `#${i.number}`, align: "center" as const, value: (r: CesData["rows"][number]) => r.values[String(i.number)] ?? null,
            render: (r: CesData["rows"][number]) => r.values[String(i.number)] ?? <span className="text-slate-300">—</span> })),
          { key: "status", header: "Status", render: (r) => <Badge tone={r.status === "complete" ? "green" : r.status === "partial" ? "amber" : "red"}>{r.status.replace("_", " ")}</Badge> },
        ]} />
      </Card>
      <ImportWizard open={open} onClose={() => setOpen(false)} kind="ces" offeringId={off.id} title="Upload course end survey responses"
        options={{ scale_min: Number(cfg.min), scale_max: Number(cfg.max) }}
        help={<>Google-Forms style export: <b>USN</b> column, optional Timestamp / Email / Name, and one column per question (numbered “1.”, “2.”…). Responses are validated against the scale {cfg.min}–{cfg.max}. Students not enrolled in this offering are rejected; re-uploading replaces a student's previous responses.</>}
        onCommitted={() => void reload()} />
    </div>
  );
}
