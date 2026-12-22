import { BookOpen } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import type { Offering } from "@/api/types";
import { useAuth } from "@/auth/AuthContext";
import { Alert, Badge, Card, EmptyState, PageHeader, Spinner, fmt } from "@/components/ui";
import { DataTable } from "@/components/ui/DataTable";
import { useApi } from "@/lib/useApi";

export function CoursesPage() {
  const { user } = useAuth();
  const nav = useNavigate();
  const [type, setType] = useState("");
  const [status, setStatus] = useState("");
  const { data, loading, error } = useApi<Offering[]>("/offerings");
  const rows = (data ?? []).filter((o) => (!type || o.course_type === type) && (!status || o.status === status));
  return (
    <div>
      <PageHeader title={user?.role === "faculty" ? "My courses" : "Course offerings"}
        subtitle={user?.role === "faculty" ? "Courses assigned to you. Open one to manage outcomes, assessments, marks and reports." : "All course offerings you can access."} />
      {error && <Alert tone="error">{error.message}</Alert>}
      <Card padded>
        {loading ? <Spinner /> : !data?.length ? (
          <EmptyState icon={<BookOpen className="h-8 w-8" />} title="No course offerings">
            {user?.role === "admin" ? "Create courses and offerings under Administration → Course catalog." : "No courses have been assigned to you yet. Contact the administrator."}
          </EmptyState>
        ) : (
          <DataTable rows={rows} rowKey={(o) => o.id} onRowClick={(o) => nav(`/courses/${o.id}`)} searchPlaceholder="Search code, title, faculty…"
            filters={<>
              <select aria-label="Filter by course type" className="input w-40" value={type} onChange={(e) => setType(e.target.value)}>
                <option value="">All types</option>{["theory", "theory_lab", "lab", "elective"].map((t) => <option key={t} value={t}>{fmt.courseType(t)}</option>)}
              </select>
              <select aria-label="Filter by status" className="input w-32" value={status} onChange={(e) => setStatus(e.target.value)}>
                <option value="">Any status</option><option value="active">Active</option><option value="closed">Closed</option>
              </select>
            </>}
            columns={[
              { key: "course_code", header: "Code", render: (o) => <span className="font-medium text-navy-700">{o.course_code}</span> },
              { key: "course_title", header: "Title", className: "whitespace-normal min-w-[200px]" },
              { key: "course_type", header: "Type", render: (o) => <Badge tone={o.course_type === "elective" ? "violet" : "blue"}>{fmt.courseType(o.course_type)}</Badge> },
              { key: "term", header: "Year / semester", value: (o) => `${o.academic_year} ${o.semester_label}`, render: (o) => <>{o.academic_year} · {o.semester_label}</> },
              { key: "batch_label", header: "Batch", render: (o) => <>{o.batch_label ?? "—"}{fmt.section(o.section)}</> },
              { key: "faculty", header: "Faculty", value: (o) => o.faculty.map((f) => f.user_name).join(", "), render: (o) => o.faculty.map((f) => f.user_name).join(", ") || <span className="text-amber-700">Unassigned</span> },
              { key: "student_count", header: "Students", align: "right" },
              { key: "co_count", header: "COs", align: "right" },
              { key: "status", header: "Status", render: (o) => <Badge tone={o.status === "active" ? "green" : "gray"}>{o.status}</Badge> },
            ]} />
        )}
      </Card>
    </div>
  );
}
