import { useState } from "react";
import type { AuditEntry, ImportBatch, Paged } from "@/api/types";
import { Alert, Badge, Button, Card, Spinner, fmt } from "@/components/ui";
import { DataTable } from "@/components/ui/DataTable";
import { useApi } from "@/lib/useApi";
import type { TabProps } from "./OfferingPage";

export function AuditTable({ entries }: { entries: AuditEntry[] }) {
  return (
    <DataTable rows={entries} rowKey={(a) => a.id} dense pageSize={25} columns={[
      { key: "created_at", header: "When", render: (a) => fmt.date(a.created_at) },
      { key: "user", header: "User", render: (a) => a.user ?? "system" },
      { key: "action", header: "Action", render: (a) => <Badge tone={a.action.includes("failed") ? "red" : a.action.startsWith("calculation") || a.action.startsWith("report") ? "violet" : "blue"}>{a.action}</Badge> },
      { key: "entity", header: "Entity", value: (a) => `${a.entity_type ?? ""} ${a.entity_id ?? ""}`, render: (a) => a.entity_type ? `${a.entity_type} #${a.entity_id}` : "—" },
      { key: "details", header: "Details", sortable: false, className: "whitespace-normal max-w-[480px]", value: (a) => JSON.stringify(a.details),
        render: (a) => <code className="block break-all text-[11px] text-slate-500">{JSON.stringify(a.details).slice(0, 220)}</code> },
    ]} />
  );
}

export function ActivityTab({ offering: off }: TabProps) {
  const [page, setPage] = useState(1);
  const audit = useApi<Paged<AuditEntry>>(`/audit?offering_id=${off.id}&page=${page}&page_size=100`);
  const imports = useApi<ImportBatch[]>(`/imports?offering_id=${off.id}`);
  return (
    <div className="space-y-4">
      <Card title="Import history" subtitle="Every uploaded file is kept with its validation result, including cancelled previews.">
        {imports.loading && !imports.data ? <Spinner /> : (
          <DataTable rows={imports.data ?? []} rowKey={(b) => b.id} dense searchable={false} empty="No imports yet." columns={[
            { key: "created_at", header: "When", render: (b) => fmt.date(b.created_at) },
            { key: "kind", header: "Type" }, { key: "filename", header: "File" }, { key: "created_by", header: "By" },
            { key: "status", header: "Status", render: (b) => <Badge tone={b.status === "committed" ? "green" : b.status === "cancelled" ? "gray" : "amber"}>{b.status}</Badge> },
            { key: "summary", header: "Rows", sortable: false, render: (b) => `${b.summary.valid ?? 0} valid · ${b.summary.warning ?? 0} warn · ${b.summary.error ?? 0} errors` },
          ]} />
        )}
      </Card>
      <Card title="Audit trail" actions={audit.data && audit.data.total > 100 && <>
        <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Newer</Button>
        <Button size="sm" variant="secondary" disabled={page * 100 >= audit.data.total} onClick={() => setPage(page + 1)}>Older</Button></>}>
        {audit.error ? <Alert tone="error">{audit.error.message}</Alert> : audit.loading && !audit.data ? <Spinner /> : <AuditTable entries={audit.data?.items ?? []} />}
      </Card>
    </div>
  );
}
