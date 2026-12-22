import { useState } from "react";
import type { AuditEntry, ImportBatch, Paged } from "@/api/types";
import { Alert, Badge, Button, Card, PageHeader, Spinner, fmt } from "@/components/ui";
import { DataTable } from "@/components/ui/DataTable";
import { Modal } from "@/components/ui/Modal";
import { useApi } from "@/lib/useApi";
import { AuditTable } from "../offering/ActivityTab";

const ACTION_GROUPS = ["", "auth", "user", "course", "offering", "enrolment", "student", "assessment", "marks", "see", "ces", "import", "calculation", "config", "report", "matrix", "co"];

export function AuditPage() {
  const [action, setAction] = useState("");
  const [page, setPage] = useState(1);
  const { data, loading, error } = useApi<Paged<AuditEntry>>(`/audit?page=${page}&page_size=100${action ? `&action=${action}` : ""}`);
  return (
    <div>
      <PageHeader title="Audit log" subtitle="Logins, configuration changes, marks modifications and submissions, imports, calculations and report generation." />
      <Card actions={<>
        <select aria-label="Action type" className="input h-8 w-44 py-1 text-xs" value={action} onChange={(e) => { setAction(e.target.value); setPage(1); }}>
          {ACTION_GROUPS.map((a) => <option key={a} value={a}>{a || "All actions"}</option>)}
        </select>
        <span className="text-xs text-slate-500">{data?.total ?? 0} entries</span>
        <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Newer</Button>
        <Button size="sm" variant="secondary" disabled={!data || page * 100 >= data.total} onClick={() => setPage(page + 1)}>Older</Button>
      </>}>
        {error ? <Alert tone="error">{error.message}</Alert> : loading && !data ? <Spinner /> : <AuditTable entries={data?.items ?? []} />}
      </Card>
    </div>
  );
}

export function ImportsPage() {
  const { data, loading, error } = useApi<ImportBatch[]>("/imports");
  const [open, setOpen] = useState<number | null>(null);
  const detail = useApi<ImportBatch>(open ? `/imports/${open}` : null);
  return (
    <div>
      <PageHeader title="Import history" subtitle="Every uploaded file with its validation outcome. Error rows are kept with their messages; nothing is discarded silently." />
      <Card>
        {error ? <Alert tone="error">{error.message}</Alert> : loading ? <Spinner /> : (
          <DataTable rows={data ?? []} rowKey={(b) => b.id} onRowClick={(b) => setOpen(b.id)} columns={[
            { key: "created_at", header: "When", render: (b) => fmt.date(b.created_at) },
            { key: "kind", header: "Type", render: (b) => <Badge tone="blue">{b.kind}</Badge> },
            { key: "filename", header: "File" },
            { key: "created_by", header: "By" },
            { key: "status", header: "Status", render: (b) => <Badge tone={b.status === "committed" ? "green" : b.status === "cancelled" ? "gray" : "amber"}>{b.status}</Badge> },
            { key: "rows", header: "Rows", sortable: false, render: (b) => `${b.summary.valid ?? 0} valid · ${b.summary.warning ?? 0} warn · ${b.summary.error ?? 0} errors` },
          ]} />
        )}
      </Card>
      {open && (
        <Modal open onClose={() => setOpen(null)} size="xl" title={detail.data ? `${detail.data.filename} (${detail.data.kind})` : "Import"}>
          {detail.loading || !detail.data ? <Spinner /> : (
            <div className="space-y-3">
              {detail.data.file_issues.map((i, k) => <Alert key={k} tone={i.level === "error" ? "error" : i.level === "warning" ? "warning" : "info"}>{i.message}</Alert>)}
              {detail.data.summary.result && <Alert tone="success" title="Result">{Object.entries(detail.data.summary.result).map(([k, v]) => `${k}: ${v}`).join(" · ")}</Alert>}
              <DataTable rows={detail.data.rows ?? []} rowKey={(r) => r.row_number} dense columns={[
                { key: "row_number", header: "Row" },
                { key: "status", header: "Status", render: (r) => <Badge tone={r.status === "valid" ? "green" : r.status === "warning" ? "amber" : "red"}>{r.status}</Badge> },
                { key: "usn", header: "USN" }, { key: "name", header: "Name", value: (r) => r.name ?? "" },
                { key: "messages", header: "Messages", className: "whitespace-normal", value: (r) => r.messages.join("; ") },
              ]} />
            </div>
          )}
        </Modal>
      )}
    </div>
  );
}
