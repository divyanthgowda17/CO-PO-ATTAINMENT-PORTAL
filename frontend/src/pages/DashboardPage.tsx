import { AlertTriangle, BookOpen, CheckCircle2, ClipboardCheck, ClipboardList, FileSpreadsheet, GraduationCap, Target } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "@/auth/AuthContext";
import { BarWithTarget, ChartCard, SimpleBars } from "@/components/charts";
import { Alert, Badge, Card, DemoBadge, EmptyState, PageHeader, ProgressBar, SelectInput, Spinner, StatCard, fmt } from "@/components/ui";
import { useApi } from "@/lib/useApi";

interface Dashboard {
  stats: { courses: number; students: number; my_courses: number; assessments_submitted: number; assessments_pending: number; incomplete_courses: number; calculated_courses: number; average_co_attainment: number | null };
  is_demo: boolean;
  courses: { offering_id: number; label: string; title: string; average: number | null; cos_met: number | null; cos_total: number | null; run_id: number | null; is_demo: boolean | null }[];
  incomplete: { offering_id: number; course_code: string; course_title: string; section: string; percent: number; issues: string[] }[];
  co_chart: { offering: string; co: string; attainment: number | null; target: number | null; met: boolean | null }[];
  semester_chart: { semester: string; average: number }[];
  component_chart: { component: string; average_points: number | null }[];
  po_chart: { po: string; value: number; courses: number }[];
  distribution: { range: string; count: number }[];
  recent_reports: { id: number; filename: string; course_code: string; created_at: string | null; created_by: string | null; is_demo: boolean }[];
}
interface Filters { academic_years: { id: number; label: string }[]; semesters: { id: number; label: string }[]; departments: { id: number; label: string }[]; faculty: { id: number; label: string }[]; course_types: string[]; offerings: { id: number; label: string }[] }

const FILTER_KEYS = ["academic_year_id", "semester_id", "department_id", "course_type", "faculty_id", "offering_id"] as const;

export function DashboardPage() {
  const { user } = useAuth();
  const [f, setF] = useState<Record<string, string>>({});
  const qs = new URLSearchParams(Object.entries(f).filter(([, v]) => v)).toString();
  const { data, loading, error } = useApi<Dashboard>(`/dashboard${qs ? `?${qs}` : ""}`);
  const opts = useApi<Filters>("/filters").data;
  const [coOffering, setCoOffering] = useState<string>("");

  const offeringsWithCo = useMemo(() => [...new Set((data?.co_chart ?? []).map((c) => c.offering))], [data]);
  const shownOffering = offeringsWithCo.includes(coOffering) ? coOffering : offeringsWithCo[0] ?? "";
  const coRows = (data?.co_chart ?? []).filter((c) => c.offering === shownOffering);

  return (
    <div>
      <PageHeader title={`Welcome, ${user?.full_name.split(" ").slice(0, 2).join(" ")}`}
        subtitle={user?.role === "faculty" ? "Your assigned courses and their attainment status" : user?.role === "coordinator" ? "Department-level attainment monitoring" : "Institution-wide overview"}
        actions={data && <DemoBadge demo={data.stats.calculated_courses ? data.is_demo : null} />} />

      <div className="mb-4 grid grid-cols-2 gap-2 rounded-lg border border-slate-200 bg-white p-3 shadow-card md:grid-cols-3 xl:grid-cols-6" role="group" aria-label="Dashboard filters">
        {opts && FILTER_KEYS.map((k) => {
          const label = { academic_year_id: "Academic year", semester_id: "Semester", department_id: "Department", course_type: "Course type", faculty_id: "Faculty", offering_id: "Course" }[k];
          const items = k === "academic_year_id" ? opts.academic_years : k === "semester_id" ? opts.semesters : k === "department_id" ? opts.departments
            : k === "faculty_id" ? opts.faculty : k === "offering_id" ? opts.offerings : opts.course_types.map((t) => ({ id: t, label: fmt.courseType(t) }));
          return (
            <SelectInput key={k} label={label} value={f[k] ?? ""} onChange={(e) => setF({ ...f, [k]: e.target.value })}>
              <option value="">All</option>
              {items.map((i) => <option key={i.id} value={i.id}>{i.label}</option>)}
            </SelectInput>
          );
        })}
      </div>

      {error && <Alert tone="error">{error.message}</Alert>}
      {loading && !data ? <Spinner /> : data && (
        <>
          {data.is_demo && data.stats.calculated_courses > 0 && (
            <Alert tone="warning" className="mb-4" title="Demonstration results">
              Attainment figures below were calculated with rules that are not institutionally approved (synthetic demo data / demo configuration). They are not official attainment records.
            </Alert>
          )}
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <StatCard label="Courses" value={data.stats.courses} hint={`${data.stats.calculated_courses} calculated`} icon={<BookOpen className="h-5 w-5" />} />
            <StatCard label="Students" value={data.stats.students} hint="Distinct enrolled" icon={<GraduationCap className="h-5 w-5" />} tone="slate" />
            <StatCard label="Assessments submitted" value={data.stats.assessments_submitted} hint={`${data.stats.assessments_pending} pending (draft)`} icon={<ClipboardCheck className="h-5 w-5" />} tone="green" />
            <StatCard label="Average CO attainment" value={fmt.pct(data.stats.average_co_attainment)} hint="Latest run per course" icon={<Target className="h-5 w-5" />} tone="navy" />
            {user?.role === "faculty" && <StatCard label="My courses" value={data.stats.my_courses} icon={<ClipboardList className="h-5 w-5" />} tone="slate" />}
            <StatCard label="Incomplete data" value={data.stats.incomplete_courses} hint="Courses with missing items" icon={<AlertTriangle className="h-5 w-5" />} tone={data.stats.incomplete_courses ? "amber" : "green"} />
          </div>

          <div className="mt-4 grid gap-4 xl:grid-cols-2">
            <ChartCard title="CO attainment vs target" subtitle="% of students attaining each CO (latest calculation)"
              rows={coRows} columns={[{ key: "co", label: "CO" }, { key: "attainment", label: "Attainment %", format: (v) => fmt.pct(v as number) },
                { key: "target", label: "Target %", format: (v) => fmt.pct(v as number) }, { key: "met", label: "Target met", format: (v) => (v === null ? "—" : v ? "✓ Met" : "✗ Not met") }]}
              actions={offeringsWithCo.length > 1 && (
                <select aria-label="Course for CO chart" className="input h-8 w-36 py-1 text-xs" value={shownOffering} onChange={(e) => setCoOffering(e.target.value)}>
                  {offeringsWithCo.map((o) => <option key={o}>{o}</option>)}
                </select>
              )}>
              <BarWithTarget data={coRows} x="co" y="attainment" yLabel="Attainment %" target="target" />
            </ChartCard>
            <ChartCard title="Course-wise comparison" subtitle="Average CO attainment per course offering"
              rows={data.courses.filter((c) => c.average !== null)} columns={[{ key: "label", label: "Course" }, { key: "title", label: "Title" },
                { key: "average", label: "Average %", format: (v) => fmt.pct(v as number) }, { key: "cos_met", label: "COs met" }]}>
              <BarWithTarget data={data.courses.filter((c) => c.average !== null)} x="label" y="average" yLabel="Average attainment %" layout="vertical" />
            </ChartCard>
            <ChartCard title={<span className="flex items-center gap-2">PO attainment overview {data.po_chart.length > 0 && <DemoBadge demo={data.is_demo} />}</span>}
              subtitle="Articulation-weighted average of CO attainment (method pending approval)"
              rows={data.po_chart} columns={[{ key: "po", label: "PO" }, { key: "value", label: "Value", format: (v) => fmt.num(v as number) }, { key: "courses", label: "Courses" }]}
              empty="No PO attainment calculated yet">
              <SimpleBars data={data.po_chart} x="po" y="value" name="PO attainment" domain={[0, 100]} />
            </ChartCard>
            <ChartCard title="CIE vs SEE vs CES contribution" subtitle="Average weighted points each component contributes to a CO score"
              rows={data.component_chart.filter((c) => c.average_points !== null)} columns={[{ key: "component", label: "Component" }, { key: "average_points", label: "Avg points", format: (v) => fmt.num(v as number) }]}>
              <SimpleBars data={data.component_chart} x="component" y="average_points" name="Average points" />
            </ChartCard>
            <ChartCard title="Semester-wise comparison" subtitle="Average CO attainment by semester"
              rows={data.semester_chart} columns={[{ key: "semester", label: "Semester" }, { key: "average", label: "Average %", format: (v) => fmt.pct(v as number) }]}>
              <SimpleBars data={data.semester_chart} x="semester" y="average" name="Average attainment" unit="%" domain={[0, 100]} />
            </ChartCard>
            <ChartCard title="Attainment distribution" subtitle="Student CO scores (all COs, latest runs)"
              rows={data.distribution.some((d) => d.count) ? data.distribution : []} columns={[{ key: "range", label: "Score range" }, { key: "count", label: "Student-CO scores" }]}>
              <SimpleBars data={data.distribution} x="range" y="count" name="Student-CO scores" />
            </ChartCard>
          </div>

          <div className="mt-4 grid gap-4 xl:grid-cols-3">
            <Card title="Courses needing attention" subtitle="Missing or incomplete data" className="xl:col-span-2" padded={false}>
              {data.incomplete.length === 0 ? (
                <div className="p-4"><EmptyState icon={<CheckCircle2 className="h-8 w-8" />} title="All visible courses are complete" /></div>
              ) : (
                <ul className="divide-y divide-slate-100">
                  {data.incomplete.map((i) => (
                    <li key={i.offering_id} className="px-4 py-3">
                      <div className="flex items-center justify-between gap-3">
                        <Link to={`/courses/${i.offering_id}`} className="text-sm font-medium text-navy-700 hover:underline">{i.course_code} · {i.course_title} ({i.section})</Link>
                        <span className="text-xs text-slate-500">{i.percent}% ready</span>
                      </div>
                      <div className="mt-1.5"><ProgressBar value={i.percent} tone={i.percent > 70 ? "green" : i.percent > 40 ? "amber" : "red"} /></div>
                      <p className="mt-1.5 text-xs text-slate-500">{i.issues.slice(0, 4).join(" · ")}{i.issues.length > 4 ? ` · +${i.issues.length - 4} more` : ""}</p>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
            <Card title="Recent reports" padded={false} actions={<Link to="/reports" className="text-xs font-medium text-navy-700 hover:underline">View all</Link>}>
              {data.recent_reports.length === 0 ? <div className="p-4"><EmptyState icon={<FileSpreadsheet className="h-8 w-8" />} title="No reports generated yet" /></div> : (
                <ul className="divide-y divide-slate-100">
                  {data.recent_reports.map((r) => (
                    <li key={r.id} className="px-4 py-2.5">
                      <p className="truncate text-sm font-medium text-slate-800" title={r.filename}>{r.course_code}</p>
                      <p className="text-xs text-slate-500">{fmt.date(r.created_at)} · {r.created_by} {r.is_demo && <Badge tone="amber" className="ml-1">demo</Badge>}</p>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
