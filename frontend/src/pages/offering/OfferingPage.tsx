import { Link, useParams, useSearchParams } from "react-router-dom";
import type { Offering } from "@/api/types";
import { Alert, Badge, PageHeader, Spinner, fmt } from "@/components/ui";
import { Tabs } from "@/components/ui/Tabs";
import { useApi } from "@/lib/useApi";
import { ActivityTab } from "./ActivityTab";
import { AssessmentsTab } from "./AssessmentsTab";
import { AttainmentTab } from "./AttainmentTab";
import { CesTab } from "./CesTab";
import { MarksTab } from "./MarksTab";
import { OutcomesTab } from "./OutcomesTab";
import { OverviewTab } from "./OverviewTab";
import { ReportsTab } from "./ReportsTab";
import { SeeTab } from "./SeeTab";

const TABS = [
  { key: "overview", label: "Overview" }, { key: "outcomes", label: "COs & CO–PO" }, { key: "assessments", label: "Assessments" },
  { key: "marks", label: "Marks entry" }, { key: "see", label: "SEE" }, { key: "ces", label: "CES" },
  { key: "attainment", label: "Attainment" }, { key: "reports", label: "Reports" }, { key: "activity", label: "Activity" },
];

export interface TabProps { offering: Offering; reloadOffering: () => void; goTo: (tab: string, params?: Record<string, string>) => void }

export function OfferingPage() {
  const { id } = useParams();
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") ?? "overview";
  const { data: off, loading, error, reload } = useApi<Offering>(`/offerings/${id}`);
  const goTo = (t: string, params: Record<string, string> = {}) => setSp({ tab: t, ...params });

  if (loading && !off) return <Spinner />;
  if (error) return <Alert tone="error" title="Cannot open this course">{error.message}</Alert>;
  if (!off) return null;
  const props: TabProps = { offering: off, reloadOffering: reload, goTo };
  return (
    <div>
      <PageHeader breadcrumb={<><Link to="/courses" className="hover:underline">Courses</Link> / {off.course_code}</>}
        title={<span className="flex flex-wrap items-center gap-2">{off.course_title}
          <Badge tone={off.course_type === "elective" ? "violet" : "blue"}>{fmt.courseType(off.course_type)}</Badge>
          {off.status === "closed" && <Badge tone="gray">Closed</Badge>}
          {!off.can_edit && <Badge tone="gray">Read-only</Badge>}</span>}
        subtitle={`${off.academic_year} · ${off.semester_label}${off.section === "ALL" ? "" : ` · Section ${off.section}`}${off.batch_label ? ` · ${off.batch_label}` : ""} · ${off.faculty.map((f) => f.user_name).join(", ") || "No faculty assigned"}`} />
      <Tabs tabs={TABS} active={tab} onChange={(k) => goTo(k)} />
      {tab === "overview" && <OverviewTab {...props} />}
      {tab === "outcomes" && <OutcomesTab {...props} />}
      {tab === "assessments" && <AssessmentsTab {...props} />}
      {tab === "marks" && <MarksTab {...props} assessmentId={sp.get("assessment")} />}
      {tab === "see" && <SeeTab {...props} />}
      {tab === "ces" && <CesTab {...props} />}
      {tab === "attainment" && <AttainmentTab {...props} />}
      {tab === "reports" && <ReportsTab {...props} />}
      {tab === "activity" && <ActivityTab {...props} />}
    </div>
  );
}
