import { AlertTriangle, BookOpen, Check, CheckCircle2, ClipboardCheck, FileSpreadsheet, GraduationCap, Target, X } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "@/auth/AuthContext";
import { BarWithTarget, ChartCard, SimpleBars } from "@/components/charts";
import { Alert, Card, EmptyState, PageHeader, ProgressBar, ProvisionalBadge, SelectInput, Spinner, StatCard, cx, fmt } from "@/components/ui";
import { useApi } from "@/lib/useApi";

interface CoCell { offering_id: number; offering: string; co: string; attainment: number | null; target: number | null; met: boolean | null }
interface Dashboard {
  stats: { courses: number; students: number; my_courses: number; assessments_submitted: number; assessments_pending: number; incomplete_courses: number; calculated_courses: number; average_co_attainment: number | null };
  is_provisional: boolean;
  courses: { offering_id: number; label: string; code: string; term: string; title: string; average: number | null; cos_met: number | null; cos_total: number | null; run_id: number | null; is_provisional: boolean | null }[];
  incomplete: { offering_id: number; course_code: string; course_title: string; section: string; percent: number; issues: string[] }[];
  co_chart: CoCell[];
  semester_chart: { semester: string; average: number }[];
  component_chart: { component: string; average_points: number | null }[];
  po_chart: { po: string; value: number; courses: number }[];
  distribution: { range: string; count: number }[];
  recent_reports: { id: number; offering_id: number; filename: string; course_code: string; course_title: string; created_at: string | null; created_by: string | null; is_provisional: boolean }[];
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

  const calculated = (data?.courses ?? []).filter((c) => c.average !== null);
  const shown = calculated.find((c) => String(c.offering_id) === coOffering) ?? calculated[0];
  const coRows = (data?.co_chart ?? []).filter((c) => c.offering_id === shown?.offering_id);

  return (
    <div>
      <PageHeader title="Dashboard"
        subtitle={user?.role === "faculty" ? "Your courses and their attainment" : user?.role === "coordinator" ? "Attainment across the department" : "Attainment across all courses"}
        actions={data && data.is_provisional && data.stats.calculated_courses > 0 && <ProvisionalBadge provisional />} />

      {opts && (
        <div className="mb-5 grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5" role="group" aria-label="Dashboard filters">
          {FILTER_KEYS.map((k) => {
            const label = { academic_year_id: "Academic year", semester_id: "Semester", department_id: "Department", course_type: "Course type", faculty_id: "Faculty", offering_id: "Course" }[k];
            const items = k === "academic_year_id" ? opts.academic_years : k === "semester_id" ? opts.semesters : k === "department_id" ? opts.departments
              : k === "faculty_id" ? opts.faculty : k === "offering_id" ? opts.offerings : opts.course_types.map((t) => ({ id: t, label: fmt.courseType(t) }));
            if (items.length < 2) return null;
            return (
              <SelectInput key={k} label={label} value={f[k] ?? ""} onChange={(e) => setF({ ...f, [k]: e.target.value })}>
                <option value="">All</option>
                {items.map((i) => <option key={i.id} value={i.id}>{i.label}</option>)}
              </SelectInput>
            );
          })}
        </div>
      )}

      {error && <Alert tone="error">{error.message}</Alert>}
      {loading && !data ? <Spinner /> : data && (
        <>
          {data.is_provisional && data.stats.calculated_courses > 0 && (
            <Alert tone="warning" className="mb-4" title="Some results are provisional">
              At least one course was calculated with rules that are not approved yet. An administrator can approve them under Calculation rules.
            </Alert>
          )}
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
            <StatCard label="Courses" value={data.stats.courses} hint={`${data.stats.calculated_courses} calculated`} icon={<BookOpen className="h-5 w-5" />} />
            <StatCard label="Students" value={data.stats.students} hint="Enrolled in these courses" icon={<GraduationCap className="h-5 w-5" />} />
            <StatCard label="Average CO attainment" value={fmt.pct(data.stats.average_co_attainment)} hint="Latest result of each course" icon={<Target className="h-5 w-5" />} />
            <StatCard label="Assessments submitted" value={data.stats.assessments_submitted} hint={`${data.stats.assessments_pending} still in draft`} icon={<ClipboardCheck className="h-5 w-5" />} />
            <StatCard label="Courses to check" value={data.stats.incomplete_courses} hint="Missing or unusual data" icon={<AlertTriangle className="h-5 w-5" />} tone={data.stats.incomplete_courses ? "amber" : "navy"} />
          </div>

          <CoGrid data={data} />

          <div className="mt-4 grid gap-4 xl:grid-cols-2">
            <ChartCard title="CO attainment against target" subtitle={shown ? `${shown.title}, ${shown.term}` : "Share of students who attained each CO"}
              rows={coRows as unknown as Record<string, unknown>[]} columns={[{ key: "co", label: "CO" }, { key: "attainment", label: "Attained", format: (v) => fmt.pct(v as number) },
                { key: "target", label: "Target", format: (v) => fmt.pct(v as number) }, { key: "met", label: "Result", format: (v) => (v === null ? "—" : v ? "Met" : "Not met") }]}
              actions={calculated.length > 1 && (
                <select aria-label="Course for CO chart" className="input h-8 w-56 py-1 text-xs" value={shown?.offering_id} onChange={(e) => setCoOffering(e.target.value)}>
                  {calculated.map((c) => <option key={c.offering_id} value={c.offering_id}>{c.title} ({c.term})</option>)}
                </select>
              )}>
              <BarWithTarget data={coRows as unknown as Record<string, unknown>[]} x="co" y="attainment" yLabel="Attained" target="target" />
            </ChartCard>
            <ChartCard title="Distribution of student scores" subtitle="CO scores of all students, latest result of each course"
              rows={data.distribution.some((d) => d.count) ? data.distribution : []} columns={[{ key: "range", label: "Score" }, { key: "count", label: "CO scores" }]}>
              <SimpleBars data={data.distribution} x="range" y="count" name="CO scores" />
            </ChartCard>
            {data.semester_chart.length > 1 && (
              <ChartCard title="Average by semester" subtitle="Average CO attainment of the courses in each semester"
                rows={data.semester_chart} columns={[{ key: "semester", label: "Semester" }, { key: "average", label: "Average", format: (v) => fmt.pct(v as number) }]}>
                <SimpleBars data={data.semester_chart} x="semester" y="average" name="Average attainment" unit="%" domain={[0, 100]} />
              </ChartCard>
            )}
            {data.po_chart.length > 0 ? (
              <ChartCard title="PO attainment" subtitle="Average over the courses that map to each PO"
                rows={data.po_chart} columns={[{ key: "po", label: "PO" }, { key: "value", label: "Attainment", format: (v) => fmt.num(v as number) }, { key: "courses", label: "Courses" }]}>
                <SimpleBars data={data.po_chart} x="po" y="value" name="PO attainment" />
              </ChartCard>
            ) : data.stats.calculated_courses > 0 && (
              <Card title="PO attainment">
                <EmptyState icon={<Target className="h-8 w-8" />} title="CO–PO levels are not entered yet">
                  PO attainment appears here once the course faculty enter the CO–PO levels under “COs &amp; CO–PO” in each course and recalculate.
                </EmptyState>
              </Card>
            )}
          </div>

          <div className="mt-4 grid gap-4 xl:grid-cols-3">
            <Card title="Courses to check" subtitle="Items that are missing or look unusual" className="xl:col-span-2" padded={false}>
              {data.incomplete.length === 0 ? (
                <div className="p-4"><EmptyState icon={<CheckCircle2 className="h-8 w-8" />} title="Every course is complete" /></div>
              ) : (
                <ul className="divide-y divide-slate-100">
                  {data.incomplete.map((i) => (
                    <li key={i.offering_id} className="px-4 py-3">
                      <div className="flex items-center justify-between gap-3">
                        <Link to={`/courses/${i.offering_id}`} className="text-sm font-medium text-navy-700 hover:underline">{i.course_code} {i.course_title}{fmt.section(i.section)}</Link>
                        <span className="shrink-0 text-xs text-slate-600">{i.percent}% ready</span>
                      </div>
                      <div className="mt-1.5"><ProgressBar value={i.percent} tone={i.percent > 70 ? "green" : i.percent > 40 ? "amber" : "red"} /></div>
                      <p className="mt-1.5 text-xs text-slate-600">{i.issues.slice(0, 4).join(" · ")}{i.issues.length > 4 ? ` · ${i.issues.length - 4} more` : ""}</p>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
            <Card title="Recent reports" padded={false} actions={<Link to="/reports" className="text-xs font-medium text-navy-700 hover:underline">View all</Link>}>
              {data.recent_reports.length === 0 ? <div className="p-4"><EmptyState icon={<FileSpreadsheet className="h-8 w-8" />} title="No reports yet" /></div> : (
                <ul className="divide-y divide-slate-100">
                  {data.recent_reports.map((r) => (
                    <li key={r.id} className="px-4 py-2.5">
                      <Link to={`/courses/${r.offering_id}?tab=reports`} className="block truncate text-sm font-medium text-navy-700 hover:underline" title={r.filename}>{r.course_code} {r.course_title}</Link>
                      <p className="text-xs text-slate-600">{fmt.date(r.created_at)}, {r.created_by}{r.is_provisional && " (provisional)"}</p>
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

/** Every course against every CO: the answer most people open the dashboard for. */
function CoGrid({ data }: { data: Dashboard }) {
  const codes = useMemo(() => [...new Set(data.co_chart.map((c) => c.co))].sort((a, b) => a.localeCompare(b, undefined, { numeric: true })), [data]);
  if (!data.courses.length) return null;
  const cell = new Map(data.co_chart.map((c) => [`${c.offering_id}:${c.co}`, c]));
  return (
    <Card className="mt-4" title="CO attainment by course" subtitle="Share of students who attained each outcome. A tick means the course target was met." padded={false}>
      <div className="overflow-x-auto">
        <table className="table-base">
          <thead><tr><th className="th pl-4">Course</th>{codes.map((c) => <th key={c} className="th text-center">{c}</th>)}<th className="th text-right">Average</th><th className="th pr-4 text-right">Targets met</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {data.courses.map((c) => (
              <tr key={c.offering_id}>
                <td className="td whitespace-normal pl-4">
                  <Link to={`/courses/${c.offering_id}${c.run_id ? "?tab=attainment" : ""}`} className="font-medium text-navy-700 hover:underline">{c.title}</Link>
                  <p className="text-xs text-slate-600">{c.code} · {c.term}</p>
                </td>
                {codes.map((co) => {
                  const x = cell.get(`${c.offering_id}:${co}`);
                  return (
                    <td key={co} className="px-1.5 py-1.5 text-center">
                      {x && x.attainment !== null ? (
                        <span title={`Target ${fmt.pct(x.target, 0)}`} className={cx("inline-flex min-w-[5rem] items-center justify-center gap-1 rounded-md px-2 py-1.5 text-sm font-medium tabular-nums",
                          x.met === false ? "bg-red-50 text-red-800" : x.met ? "bg-emerald-50 text-emerald-800" : "bg-slate-100 text-slate-700")}>
                          {x.met === null ? null : x.met ? <Check className="h-3.5 w-3.5" aria-label="Target met" /> : <X className="h-3.5 w-3.5" aria-label="Target not met" />}{fmt.pct(x.attainment)}
                        </span>
                      ) : <span className="text-slate-400">–</span>}
                    </td>
                  );
                })}
                <td className="td text-right font-semibold tabular-nums text-slate-900">{c.average === null ? <span className="font-normal text-slate-500">Not calculated</span> : fmt.pct(c.average)}</td>
                <td className="td pr-4 text-right tabular-nums">{c.cos_met === null ? "–" : `${c.cos_met} of ${c.cos_total}`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}
