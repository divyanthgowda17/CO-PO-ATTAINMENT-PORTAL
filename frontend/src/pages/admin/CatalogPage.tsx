import { CalendarPlus, Pencil, Plus } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, apiError, type ApiErrorInfo } from "@/api/client";
import type { CalcConfig, Course, Department, Offering, Program, Semester } from "@/api/types";
import { Badge, Button, Card, ErrorList, PageHeader, SelectInput, Spinner, TextInput, fmt } from "@/components/ui";
import { DataTable } from "@/components/ui/DataTable";
import { Modal } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import { useApi } from "@/lib/useApi";

export function CatalogPage() {
  const nav = useNavigate();
  const courses = useApi<Course[]>("/courses");
  const depts = useApi<Department[]>("/departments");
  const programs = useApi<Program[]>("/programs");
  const offerings = useApi<Offering[]>("/offerings");
  const [edit, setEdit] = useState<Course | "new" | null>(null);
  const [offerFor, setOfferFor] = useState<Course | null>(null);
  const count = (cid: number) => (offerings.data ?? []).filter((o) => o.course_id === cid).length;
  return (
    <div>
      <PageHeader title="Course catalog" subtitle="Courses and their offerings (a course run in a semester and section, with faculty and a roster)."
        actions={<Button icon={<Plus className="h-4 w-4" />} onClick={() => setEdit("new")} disabled={!programs.data?.length}>New course</Button>} />
      <Card>
        {courses.loading ? <Spinner /> : (
          <DataTable rows={courses.data ?? []} rowKey={(c) => c.id} columns={[
            { key: "code", header: "Code", render: (c) => <span className="font-medium">{c.code}</span> },
            { key: "title", header: "Title" },
            { key: "course_type", header: "Type", render: (c) => <Badge tone={c.course_type === "elective" ? "violet" : "blue"}>{fmt.courseType(c.course_type)}</Badge> },
            { key: "credits", header: "Credits", align: "right" },
            { key: "department", header: "Dept", value: (c) => depts.data?.find((d) => d.id === c.department_id)?.code },
            { key: "offerings", header: "Offerings", align: "right", value: (c) => count(c.id) },
            { key: "actions", header: "", sortable: false, render: (c) => (
              <div className="flex justify-end gap-1">
                <Button size="sm" variant="ghost" aria-label={`Edit ${c.code}`} icon={<Pencil className="h-3.5 w-3.5" />} onClick={() => setEdit(c)} />
                <Button size="sm" variant="secondary" icon={<CalendarPlus className="h-3.5 w-3.5" />} onClick={() => setOfferFor(c)}>New offering</Button>
              </div>) },
          ]} />
        )}
      </Card>
      {edit && <CourseDialog course={edit === "new" ? null : edit} depts={depts.data ?? []} programs={programs.data ?? []} onClose={() => setEdit(null)} onSaved={courses.reload} />}
      {offerFor && <OfferingDialog course={offerFor} onClose={() => setOfferFor(null)} onCreated={(o) => nav(`/courses/${o.id}`)} />}
    </div>
  );
}

function CourseDialog({ course, depts, programs, onClose, onSaved }: { course: Course | null; depts: Department[]; programs: Program[]; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const [f, setF] = useState({ code: course?.code ?? "", title: course?.title ?? "", course_type: course?.course_type ?? "theory", credits: String(course?.credits ?? ""),
    department_id: String(course?.department_id ?? depts[0]?.id ?? ""), program_id: String(course?.program_id ?? programs[0]?.id ?? "") });
  const [err, setErr] = useState<ApiErrorInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true); setErr(null);
    const body = { ...f, credits: f.credits ? Number(f.credits) : null, department_id: Number(f.department_id), program_id: Number(f.program_id) };
    try { course ? await api.put(`/courses/${course.id}`, body) : await api.post("/courses", body); toast.success("Course saved"); onSaved(); onClose(); }
    catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  return (
    <Modal open onClose={onClose} title={course ? `Edit ${course.code}` : "New course"} footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button>
      <Button loading={busy} disabled={f.code.length < 2 || f.title.length < 2} onClick={save}>Save</Button></>}>
      {err && <div className="mb-3"><ErrorList message={err.message} errors={err.errors} /></div>}
      <div className="grid gap-3 sm:grid-cols-2">
        <TextInput label="Course code" value={f.code} onChange={(e) => setF({ ...f, code: e.target.value.toUpperCase() })} />
        <SelectInput label="Course type" value={f.course_type} onChange={(e) => setF({ ...f, course_type: e.target.value as Course["course_type"] })}>
          {["theory", "theory_lab", "lab", "elective"].map((t) => <option key={t} value={t}>{fmt.courseType(t)}</option>)}</SelectInput>
        <TextInput className="sm:col-span-2" label="Title" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
        <TextInput label="Credits" inputMode="decimal" value={f.credits} onChange={(e) => setF({ ...f, credits: e.target.value })} />
        <SelectInput label="Department" value={f.department_id} onChange={(e) => setF({ ...f, department_id: e.target.value })}>{depts.map((d) => <option key={d.id} value={d.id}>{d.code}</option>)}</SelectInput>
        <SelectInput label="Program" value={f.program_id} onChange={(e) => setF({ ...f, program_id: e.target.value })}>{programs.map((p) => <option key={p.id} value={p.id}>{p.code}</option>)}</SelectInput>
      </div>
    </Modal>
  );
}

function OfferingDialog({ course, onClose, onCreated }: { course: Course; onClose: () => void; onCreated: (o: Offering) => void }) {
  const toast = useToast();
  const sems = useApi<Semester[]>("/semesters");
  const configs = useApi<CalcConfig[]>("/configs");
  const [f, setF] = useState({ semester_id: "", section: "A", batch_label: "", see_mode: "co_wise", calculation_config_id: "" });
  const [err, setErr] = useState<ApiErrorInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const semId = f.semester_id || String(sems.data?.[0]?.id ?? "");
  const save = async () => {
    setBusy(true); setErr(null);
    try {
      const r = await api.post<Offering>("/offerings", { course_id: course.id, semester_id: Number(semId), section: f.section, batch_label: f.batch_label || null,
        see_mode: f.see_mode, calculation_config_id: f.calculation_config_id ? Number(f.calculation_config_id) : null });
      toast.success("Offering created", "Next: assign faculty and enrol students."); onCreated(r.data);
    } catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  return (
    <Modal open onClose={onClose} title={`New offering: ${course.code}`} footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button>
      <Button loading={busy} disabled={!semId || !f.section} onClick={save}>Create offering</Button></>}>
      {err && <div className="mb-3"><ErrorList message={err.message} errors={err.errors} /></div>}
      <div className="grid gap-3 sm:grid-cols-2">
        <SelectInput label="Semester" value={semId} onChange={(e) => setF({ ...f, semester_id: e.target.value })}>
          {(sems.data ?? []).map((s) => <option key={s.id} value={s.id}>{s.academic_year_label} · {s.label}</option>)}</SelectInput>
        <TextInput label="Section" value={f.section} onChange={(e) => setF({ ...f, section: e.target.value.toUpperCase() })} />
        <TextInput label="Batch label" placeholder="2024 Batch" value={f.batch_label} onChange={(e) => setF({ ...f, batch_label: e.target.value })} />
        <SelectInput label="SEE format" value={f.see_mode} onChange={(e) => setF({ ...f, see_mode: e.target.value })}>
          <option value="co_wise">CO-wise scores</option><option value="question_wise">Question-wise marks</option></SelectInput>
        <SelectInput className="sm:col-span-2" label="Calculation rules" value={f.calculation_config_id} onChange={(e) => setF({ ...f, calculation_config_id: e.target.value })}>
          <option value="">Institution default</option>{(configs.data ?? []).filter((c) => c.status !== "archived").map((c) => <option key={c.id} value={c.id}>{c.name} v{c.version} ({c.status})</option>)}</SelectInput>
      </div>
    </Modal>
  );
}
