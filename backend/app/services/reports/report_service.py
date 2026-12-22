"""Generate and store the six-sheet workbook for a calculation run."""
import hashlib
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import CalculationRun, CesResponse, CesSurvey, CourseOffering, GeneratedReport, Student, User
from app.services.engine.co_engine import CalculationInput, calculate, deserialize_input
from app.services.engine.params import CalculationParams
from app.services.reports.excel_report import ReportData, build_workbook


def full_precision(run: CalculationRun, inp: CalculationInput) -> dict:
    """The run's results with 6 decimals instead of 2.

    Stored results are rounded for display. Excel recalculates from the numbers in the cells, so
    with rounded inputs a student a hair below the threshold could turn into YES there. If the
    recalculation does not reproduce the run's decisions, the stored results are used unchanged.
    """
    params = CalculationParams.model_validate(run.config_snapshot)
    params.rounding_decimals = 6
    fresh = calculate(inp, params)
    decided = lambda res: [(s["usn"], [c["attained"] for c in s["cos"].values()]) for s in res["students"]]
    if decided(fresh) != decided(run.results):
        return run.results
    return {**run.results, "students": fresh["students"], "cos": fresh["cos"]}


def build_report_data(db: Session, run: CalculationRun) -> ReportData:
    off: CourseOffering = db.get(CourseOffering, run.offering_id)
    inp = deserialize_input(run.input_snapshot)  # the exact data the run used
    co_meta = {c.id: c for c in off.outcomes}
    emails = {s.id: s.email for s in db.scalars(select(Student).where(Student.id.in_([s.id for s in inp.students] or [0])))}
    cie = [{"id": a.id, "name": a.name, "include": a.include, "status": a.status,
            "scale": a.scale, "group": a.group, "best_of": a.best_of,
            "questions": [{"id": q.id, "label": q.label, "max_marks": q.max_marks, "co_ids": q.co_ids, "co_shares": q.co_shares}
                          for q in a.questions],
            "marks": a.marks, "attendance": a.attendance}
           for a in inp.cie if a.include]
    ces = None
    survey = db.scalar(select(CesSurvey).where(CesSurvey.offering_id == off.id))
    if inp.ces and survey:
        item_text = {i.id: (i.number, i.text) for i in survey.items}
        items = sorted(
            [{"id": iid, "number": item_text.get(iid, (0, ""))[0], "text": item_text.get(iid, (0, f"Item {iid}"))[1],
              "co_ids": cids} for iid, cids in inp.ces.item_cos.items()], key=lambda x: x["number"])
        responded = {}
        for r in db.scalars(select(CesResponse).where(CesResponse.item_id.in_(list(inp.ces.item_cos) or [0]))):
            if r.responded_at and r.student_id not in responded:
                responded[r.student_id] = r.responded_at.replace(tzinfo=None)
        ces = {"scale_min": inp.ces.scale_min, "scale_max": inp.ces.scale_max, "items": items,
               "responses": inp.ces.responses, "responded_at": responded}
    snap = run.results.get("po_snapshot", {})
    sem = off.semester
    return ReportData(
        institution=get_settings().institution_name, department=off.course.department.name,
        semester_label=sem.label, program_code=off.course.program.code,
        batch_label=off.batch_label or sem.academic_year.label,
        course_code=off.course.code, course_title=off.course.title,
        faculty=[a.user.full_name for a in off.assignments if a.role == "instructor"],
        cos=[{"id": c.id, "code": c.code, "description": co_meta[c.id].description if c.id in co_meta else "",
              "syllabus_weight": co_meta[c.id].syllabus_weight if c.id in co_meta else None,
              "target_fraction": c.target_fraction, "cie_max_marks": c.cie_max_marks, "adjusted_target_fraction": c.adjusted_target_fraction} for c in inp.cos],
        students=[{"id": s.id, "usn": s.usn, "name": s.name, "eligibility": s.eligibility, "email": emails.get(s.id)}
                  for s in inp.students],
        cie=cie, see_mode=inp.see_mode,
        see_co={k: {"percent": v.percent, "status": v.status} for k, v in inp.see_co.items()},
        ces=ces, params=run.config_snapshot, results=full_precision(run, inp), run_id=run.id, config_label=run.config_label,
        config_status=run.config_status, fingerprint=run.input_fingerprint, is_provisional=run.is_provisional,
        pos=snap.get("pos", []), mappings=snap.get("mappings", []),
    )


def generate_report(db: Session, run: CalculationRun, user: User) -> GeneratedReport:
    data = build_report_data(db, run)
    content, preview = build_workbook(data)
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", f"{data.course_code}_{data.course_title}")[:60]
    fname = f"{safe}_{data.batch_label.replace(' ', '_')}_run{run.id}{'_PROVISIONAL' if run.is_provisional else ''}.xlsx"
    rep = GeneratedReport(offering_id=run.offering_id, run_id=run.id, filename=fname, content=content,
                          size_bytes=len(content), sha256=hashlib.sha256(content).hexdigest(), is_provisional=run.is_provisional,
                          preview=preview, created_by_id=user.id)
    db.add(rep)
    db.flush()
    return rep
