import { Download, Eye, FileSpreadsheet } from "lucide-react";
import { useState } from "react";
import { api, downloadFile } from "@/api/client";
import type { Report, RunSummary } from "@/api/types";
import { SheetPreview } from "@/components/SheetPreview";
import { Alert, Badge, Button, Card, ProvisionalBadge, EmptyState, Spinner, fmt } from "@/components/ui";
import { DataTable } from "@/components/ui/DataTable";
import { Modal } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import { useApi } from "@/lib/useApi";
import type { TabProps } from "./OfferingPage";

export function ReportPreviewModal({ reportId, onClose }: { reportId: number; onClose: () => void }) {
  const toast = useToast();
  const { data, loading, error } = useApi<Report>(`/reports/${reportId}/preview`);
  return (
    <Modal open onClose={onClose} size="xl" title={data ? <span className="flex items-center gap-2">{data.filename} <ProvisionalBadge provisional={data.is_provisional} /></span> : "Report preview"}
      footer={<>
        <Button variant="secondary" onClick={onClose}>Close</Button>
        {data && <Button icon={<Download className="h-4 w-4" />} onClick={async () => { try { await downloadFile(`/reports/${data.id}/download`, data.filename); toast.success("Download started"); } catch (e) { toast.fromError(e); } }}>Download .xlsx</Button>}
      </>}>
      {loading && <Spinner />}
      {error && <Alert tone="error">{error.message}</Alert>}
      {data?.preview && <>
        <p className="mb-2 text-xs text-slate-500">Computed values are shown. The downloaded workbook contains the template's live formulas (SUM, weighted columns, IF/COUNTIF) where they reproduce the engine's result; other cells carry a comment explaining the engine value.</p>
        <SheetPreview sheets={data.preview.sheets} />
      </>}
    </Modal>
  );
}

export function ReportsTab({ offering: off, goTo }: TabProps) {
  const toast = useToast();
  const reports = useApi<Report[]>(`/offerings/${off.id}/reports`);
  const runs = useApi<RunSummary[]>(`/offerings/${off.id}/runs`);
  const [preview, setPreview] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const latest = runs.data?.[0];

  const generate = async () => {
    if (!latest) return;
    setBusy(true);
    try {
      const r = await api.post<Report>(`/runs/${latest.id}/report`);
      toast.success("Report generated", r.data.filename);
      await reports.reload();
      setPreview(r.data.id);
    } catch (e) { toast.fromError(e); } finally { setBusy(false); }
  };

  return (
    <div className="space-y-4">
      <Card title="Standard six-sheet workbook" subtitle="1. Course Details · 2. Student List · 3. CIE · 4. SEE · 5. CES · 6. CO Attainment — generated from a stored calculation run, so the report always matches that run. Graphs are on sheets 1 and 6.">
        {runs.loading && !runs.data ? <Spinner /> : !latest ? (
          <EmptyState title="Calculate attainment first" action={<Button onClick={() => goTo("attainment")}>Go to attainment</Button>}>Reports are generated from a calculation run.</EmptyState>
        ) : (
          <div className="flex flex-wrap items-center gap-3">
            <div className="text-sm text-slate-600">Latest run <b>#{latest.id}</b> · {fmt.date(latest.created_at)} · {latest.config_label} <ProvisionalBadge provisional={latest.is_provisional} /></div>
            <Button className="ml-auto" icon={<FileSpreadsheet className="h-4 w-4" />} loading={busy} onClick={generate}>Generate report from run #{latest.id}</Button>
          </div>
        )}
      </Card>
      <Card title="Generated reports" padded>
        <DataTable rows={reports.data ?? []} rowKey={(r) => r.id} searchable={false} empty="No reports generated yet." columns={[
          { key: "filename", header: "File", className: "whitespace-normal", render: (r) => <span className="font-medium">{r.filename}</span> },
          { key: "run_id", header: "Run", render: (r) => `#${r.run_id}` },
          { key: "is_provisional", header: "Status", render: (r) => r.is_provisional ? <Badge tone="amber">Provisional</Badge> : <Badge tone="green">Final</Badge> },
          { key: "created_at", header: "Generated", render: (r) => fmt.date(r.created_at) },
          { key: "created_by", header: "By" },
          { key: "size_bytes", header: "Size", align: "right", render: (r) => `${(r.size_bytes / 1024).toFixed(0)} KB` },
          { key: "actions", header: "", sortable: false, render: (r) => (
            <div className="flex justify-end gap-1">
              <Button size="sm" variant="secondary" icon={<Eye className="h-3.5 w-3.5" />} onClick={() => setPreview(r.id)}>Preview</Button>
              <Button size="sm" variant="secondary" icon={<Download className="h-3.5 w-3.5" />} aria-label={`Download ${r.filename}`}
                onClick={async () => { try { await downloadFile(`/reports/${r.id}/download`, r.filename); } catch (e) { toast.fromError(e); } }} />
            </div>) },
        ]} />
      </Card>
      {preview && <ReportPreviewModal reportId={preview} onClose={() => setPreview(null)} />}
    </div>
  );
}
