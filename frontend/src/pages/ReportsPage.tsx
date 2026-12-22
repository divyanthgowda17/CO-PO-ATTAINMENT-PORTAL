import { Download, Eye } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { downloadFile } from "@/api/client";
import type { Report } from "@/api/types";
import { Alert, Badge, Button, Card, PageHeader, Spinner, fmt } from "@/components/ui";
import { DataTable } from "@/components/ui/DataTable";
import { useToast } from "@/components/ui/Toast";
import { useApi } from "@/lib/useApi";
import { ReportPreviewModal } from "./offering/ReportsTab";

export function ReportsPage() {
  const toast = useToast();
  const { data, loading, error } = useApi<Report[]>("/reports?limit=100");
  const [preview, setPreview] = useState<number | null>(null);
  return (
    <div>
      <PageHeader title="Reports" subtitle="Six-sheet CO attainment workbooks generated for the courses you can access. Generate new reports from a course's Reports tab." />
      {error && <Alert tone="error">{error.message}</Alert>}
      <Card>
        {loading && !data ? <Spinner /> : (
          <DataTable rows={data ?? []} rowKey={(r) => r.id} empty="No reports generated yet." columns={[
            { key: "course_code", header: "Course", render: (r) => <Link className="font-medium text-navy-700 hover:underline" to={`/courses/${r.offering_id}?tab=reports`}>{r.course_code}{fmt.section(r.section)}</Link> },
            { key: "course_title", header: "Title" },
            { key: "filename", header: "File", className: "whitespace-normal" },
            { key: "is_provisional", header: "Status", render: (r) => r.is_provisional ? <Badge tone="amber">Provisional</Badge> : <Badge tone="green">Final</Badge> },
            { key: "created_at", header: "Generated", render: (r) => fmt.date(r.created_at) },
            { key: "created_by", header: "By" },
            { key: "actions", header: "", sortable: false, render: (r) => (
              <div className="flex justify-end gap-1">
                <Button size="sm" variant="secondary" icon={<Eye className="h-3.5 w-3.5" />} onClick={() => setPreview(r.id)}>Preview</Button>
                <Button size="sm" variant="secondary" aria-label={`Download ${r.filename}`} icon={<Download className="h-3.5 w-3.5" />}
                  onClick={async () => { try { await downloadFile(`/reports/${r.id}/download`, r.filename); } catch (e) { toast.fromError(e); } }} />
              </div>) },
          ]} />
        )}
      </Card>
      {preview && <ReportPreviewModal reportId={preview} onClose={() => setPreview(null)} />}
    </div>
  );
}
