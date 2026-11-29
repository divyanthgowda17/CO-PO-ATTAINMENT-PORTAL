import { CheckCircle2, FileUp, Pencil, Trash2, Upload } from "lucide-react";
import type { ReactNode } from "react";
import { useMemo, useRef, useState } from "react";
import { api, apiError, type ApiErrorInfo } from "@/api/client";
import type { ImportBatch, ImportRow } from "@/api/types";
import { Alert, Badge, Button, ErrorList, SelectInput, TextInput, cx } from "@/components/ui";
import { Modal, useConfirm } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";

const STATUS_TONE = { valid: "green", warning: "amber", error: "red" } as const;

export interface ImportWizardProps {
  open: boolean;
  onClose: () => void;
  kind: "students" | "enrolments" | "assessment_marks" | "see_co" | "ces";
  title: string;
  offeringId?: number;
  assessmentId?: number;
  /** Extra options sent with the upload (e.g. program_id); rendered by `optionsForm`. */
  options?: Record<string, unknown>;
  optionsForm?: ReactNode;
  optionsValid?: boolean;
  help?: ReactNode;
  onCommitted?: (b: ImportBatch) => void;
}

/** Upload -> detect columns -> preview & validate -> correct / exclude rows -> commit or cancel -> summary. */
export function ImportWizard(p: ImportWizardProps) {
  const toast = useToast();
  const confirm = useConfirm();
  const fileRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [sheet, setSheet] = useState<string>("");
  const [batch, setBatch] = useState<ImportBatch | null>(null);
  const [err, setErr] = useState<ApiErrorInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const [filter, setFilter] = useState<"all" | "error" | "warning" | "valid">("all");
  const [editing, setEditing] = useState<ImportRow | null>(null);

  const reset = () => { setFile(null); setSheet(""); setBatch(null); setErr(null); setFilter("all"); };
  const close = () => {
    if (batch?.status === "preview") {
      confirm.ask({ title: "Discard this import?", message: "Nothing has been imported yet. The preview will be cancelled and kept in the import history.",
        confirmLabel: "Discard", tone: "danger", onConfirm: async () => { await api.post(`/imports/${batch.id}/cancel`).catch(() => undefined); reset(); p.onClose(); } });
      return;
    }
    reset();
    p.onClose();
  };

  const upload = async (sheetName?: string) => {
    if (!file) return;
    setBusy(true); setErr(null);
    const fd = new FormData();
    fd.append("kind", p.kind);
    fd.append("file", file);
    if (p.offeringId) fd.append("offering_id", String(p.offeringId));
    if (p.assessmentId) fd.append("assessment_id", String(p.assessmentId));
    if (sheetName) fd.append("sheet", sheetName);
    fd.append("options", JSON.stringify(p.options ?? {}));
    try {
      if (batch?.status === "preview") await api.post(`/imports/${batch.id}/cancel`).catch(() => undefined);
      const r = await api.post<ImportBatch>("/imports/preview", fd);
      setBatch(r.data);
      setSheet(r.data.sheet ?? "");
    } catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };

  const act = async (fn: () => Promise<{ data: ImportBatch }>) => {
    setBusy(true); setErr(null);
    try { const r = await fn(); setBatch(r.data); return r.data; } catch (e) { setErr(apiError(e)); return null; } finally { setBusy(false); }
  };

  const commit = async () => {
    if (!batch) return;
    const b = await act(() => api.post(`/imports/${batch.id}/commit`));
    if (b) { toast.success("Import completed", `${b.summary.imported_rows} rows imported`); p.onCommitted?.(b); }
  };

  const rows = useMemo(() => (batch?.rows ?? []).filter((r) => filter === "all" || r.status === filter), [batch, filter]);
  const fileErrors = batch?.file_issues.filter((i) => i.level === "error") ?? [];
  const importable = (batch?.summary.valid ?? 0) + (batch?.summary.warning ?? 0);
  const fieldKeys = Object.keys(batch?.columns ?? {});

  return (
    <Modal open={p.open} onClose={close} title={p.title} size="xl" footer={
      batch?.status === "committed" ? <Button onClick={() => { reset(); p.onClose(); }}>Done</Button> : batch ? <>
        <Button variant="secondary" onClick={close} disabled={busy}>Cancel import</Button>
        <Button variant="secondary" onClick={() => { void api.post(`/imports/${batch.id}/cancel`).catch(() => undefined); setBatch(null); }} disabled={busy}>Choose another file</Button>
        <Button onClick={commit} loading={busy} disabled={fileErrors.length > 0 || importable === 0} icon={<CheckCircle2 className="h-4 w-4" />}>
          Import {importable} valid row{importable === 1 ? "" : "s"}
        </Button>
      </> : <>
        <Button variant="secondary" onClick={close}>Cancel</Button>
        <Button onClick={() => upload()} loading={busy} disabled={!file || p.optionsValid === false} icon={<Upload className="h-4 w-4" />}>Upload &amp; preview</Button>
      </>}>
      {confirm.dialog}
      {err && <div className="mb-3"><ErrorList message={err.message} errors={err.errors} /></div>}

      {!batch && (
        <div className="space-y-4">
          {p.help && <Alert tone="info">{p.help}</Alert>}
          {p.optionsForm}
          <div className={cx("flex flex-col items-center justify-center rounded-lg border-2 border-dashed px-6 py-10 text-center", file ? "border-navy-300 bg-navy-50/40" : "border-slate-300")}
            onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); const f = e.dataTransfer.files[0]; if (f) setFile(f); }}>
            <FileUp className="mb-2 h-8 w-8 text-slate-400" />
            <p className="text-sm text-slate-600">{file ? <><span className="font-medium">{file.name}</span> · {(file.size / 1024).toFixed(1)} KB</> : "Drag an .xlsx or .csv file here"}</p>
            <input ref={fileRef} type="file" accept=".xlsx,.xlsm,.csv" className="hidden" aria-label="Choose file" data-testid="import-file"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
            <Button className="mt-3" variant="secondary" size="sm" onClick={() => fileRef.current?.click()}>Browse…</Button>
          </div>
        </div>
      )}

      {batch && batch.status === "committed" && (
        <div className="space-y-3">
          <Alert tone="success" title={`Imported ${batch.summary.imported_rows} rows from ${batch.filename}`}>
            {Object.entries(batch.summary.result ?? {}).map(([k, v]) => `${k.replace(/_/g, " ")}: ${v}`).join(" · ")}
          </Alert>
          {(batch.summary.not_imported_rows?.length ?? 0) > 0 && (
            <Alert tone="warning" title={`${batch.summary.not_imported_rows!.length} rows were not imported (errors)`}>
              <ul className="mt-1 max-h-48 list-disc overflow-auto pl-4 text-xs">
                {batch.summary.not_imported_rows!.map((r) => <li key={r.row_number}>Row {r.row_number} {r.usn}: {r.messages.join("; ")}</li>)}
              </ul>
            </Alert>
          )}
        </div>
      )}

      {batch && batch.status === "preview" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <span className="font-medium text-slate-700">{batch.filename}</span>
            {batch.sheets.length > 1 && (
              <select aria-label="Worksheet" className="input h-8 w-auto py-1 text-xs" value={sheet} onChange={(e) => { setSheet(e.target.value); void upload(e.target.value); }}>
                {batch.sheets.map((s) => <option key={s}>{s}</option>)}
              </select>
            )}
            <Badge tone="gray">{batch.summary.total} rows</Badge>
            <Badge tone="green">{batch.summary.valid} valid</Badge>
            <Badge tone="amber">{batch.summary.warning} warnings</Badge>
            <Badge tone="red">{batch.summary.error} errors</Badge>
          </div>

          {batch.file_issues.length > 0 && (
            <div className="space-y-1.5">
              {batch.file_issues.map((i, k) => <Alert key={k} tone={i.level === "error" ? "error" : i.level === "warning" ? "warning" : "info"}>{i.message}</Alert>)}
            </div>
          )}

          <details className="rounded-md border border-slate-200 bg-slate-50 p-3" open={fileErrors.length > 0}>
            <summary className="cursor-pointer text-sm font-medium text-slate-700">Column mapping ({fieldKeys.filter((k) => batch.columns[k]).length}/{fieldKeys.length} identified)</summary>
            <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
              {fieldKeys.map((k) => (
                <SelectInput key={k} label={k.replace(/^q:\d+$/, "question").replace(/^(co|item):/, "$1 ")} value={batch.columns[k] ?? ""}
                  onChange={(e) => act(() => api.patch(`/imports/${batch.id}/columns`, { columns: { [k]: e.target.value || null } }))}>
                  <option value="">— not in file —</option>
                  {batch.headers.map((h) => <option key={h} value={h}>{h.length > 50 ? h.slice(0, 50) + "…" : h}</option>)}
                </SelectInput>
              ))}
            </div>
          </details>

          <div className="flex items-center gap-2">
            {(["all", "error", "warning", "valid"] as const).map((s) => (
              <Button key={s} size="sm" variant={filter === s ? "primary" : "secondary"} onClick={() => setFilter(s)}>{s === "all" ? "All rows" : s[0].toUpperCase() + s.slice(1)}</Button>
            ))}
          </div>
          <div className="max-h-[45vh] overflow-auto rounded-md border border-slate-200">
            <table className="table-base">
              <thead className="sticky top-0"><tr>
                <th className="th">Row</th><th className="th">Status</th><th className="th">USN</th><th className="th">Name</th><th className="th">Messages</th><th className="th">Actions</th>
              </tr></thead>
              <tbody className="divide-y divide-slate-100">
                {rows.length === 0 && <tr><td colSpan={6} className="td text-center text-slate-500">No rows in this view.</td></tr>}
                {rows.map((r) => (
                  <tr key={r.row_number} className={cx(r.status === "error" && "bg-red-50/40")}>
                    <td className="td">{r.row_number}</td>
                    <td className="td"><Badge tone={STATUS_TONE[r.status]}>{r.status}{r.action === "skip" ? " · skip" : ""}</Badge></td>
                    <td className="td font-mono text-xs">{r.usn || "—"}</td>
                    <td className="td">{r.name ?? "—"}</td>
                    <td className="td whitespace-normal text-xs text-slate-600">{r.messages.join("; ") || "OK"}</td>
                    <td className="td">
                      <div className="flex gap-1">
                        <Button size="sm" variant="ghost" aria-label={`Correct row ${r.row_number}`} icon={<Pencil className="h-3.5 w-3.5" />} onClick={() => setEditing(r)} />
                        <Button size="sm" variant="ghost" aria-label={`Exclude row ${r.row_number}`} icon={<Trash2 className="h-3.5 w-3.5" />}
                          onClick={() => confirm.ask({ title: `Exclude row ${r.row_number}?`, message: "The row will not be imported. The exclusion is recorded in the import history and audit log.",
                            confirmLabel: "Exclude", tone: "danger", onConfirm: async () => { await act(() => api.delete(`/imports/${batch.id}/rows/${r.row_number}`)); } })} />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-xs text-slate-500">Rows with errors are never imported silently: correct them here, exclude them explicitly, or fix the file and upload again. Warnings are imported with their notes.</p>
        </div>
      )}
      {editing && batch && (
        <RowEditor row={editing} onClose={() => setEditing(null)} onSave={async (raw) => {
          const b = await act(() => api.patch(`/imports/${batch.id}/rows/${editing.row_number}`, { raw }));
          if (b) setEditing(null);
        }} />
      )}
    </Modal>
  );
}

function RowEditor({ row, onClose, onSave }: { row: ImportRow; onClose: () => void; onSave: (raw: Record<string, string | null>) => Promise<void> }) {
  const [vals, setVals] = useState<Record<string, string>>(Object.fromEntries(Object.entries(row.raw).map(([k, v]) => [k, v === null ? "" : String(v)])));
  const [busy, setBusy] = useState(false);
  return (
    <Modal open onClose={onClose} title={`Correct row ${row.row_number}`} size="lg" footer={<>
      <Button variant="secondary" onClick={onClose}>Cancel</Button>
      <Button loading={busy} onClick={async () => { setBusy(true); try { await onSave(Object.fromEntries(Object.entries(vals).map(([k, v]) => [k, v === "" ? null : v]))); } finally { setBusy(false); } }}>Save &amp; re-validate</Button>
    </>}>
      {row.messages.length > 0 && <Alert tone={row.status === "error" ? "error" : "warning"} className="mb-3">{row.messages.join("; ")}</Alert>}
      <div className="grid gap-3 sm:grid-cols-2">
        {Object.keys(vals).map((k) => <TextInput key={k} label={k.length > 40 ? k.slice(0, 40) + "…" : k} value={vals[k]} onChange={(e) => setVals({ ...vals, [k]: e.target.value })} />)}
      </div>
    </Modal>
  );
}
