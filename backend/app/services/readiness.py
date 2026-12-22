"""Data-completeness checks for an offering (used before calculation and on dashboards)."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Assessment, AssessmentQuestion, CesResponse, CesSurvey, CoPoMapping, CourseOffering, Enrolment, SeeCoScore, StudentMark,
)


def readiness(db: Session, off: CourseOffering) -> dict:
    checks: list[dict] = []

    def add(key, ok, label, detail="", level="error"):
        checks.append({"key": key, "ok": bool(ok), "label": label, "detail": detail, "level": "ok" if ok else level})

    students = db.scalar(select(func.count()).select_from(Enrolment).where(Enrolment.offering_id == off.id)) or 0
    add("roster", students > 0, "Students enrolled", f"{students} enrolled")
    add("faculty", bool(off.assignments), "Faculty assigned", ", ".join(a.user.full_name for a in off.assignments), "warning")
    cos = off.outcomes
    add("cos", bool(cos), "Course outcomes defined", f"{len(cos)} COs")
    no_target = [c.code for c in cos if c.target_fraction is None]
    add("targets", cos and not no_target, "CO targets set", ("Missing: " + ", ".join(no_target)) if no_target else "All set", "warning")

    cie = db.scalars(select(Assessment).where(Assessment.offering_id == off.id, Assessment.component == "CIE")).all()
    drafts = [a.name for a in cie if a.status == "draft" and a.include_in_attainment]
    add("cie", bool(cie), "CIE assessments configured", f"{len(cie)} assessments")
    add("cie_submitted", cie and not drafts, "CIE assessments submitted",
        ("Draft: " + ", ".join(drafts)) if drafts else f"{len(cie)} submitted", "warning")
    unmapped = [f"{a.name} Q{q.label}" for a in cie for q in a.questions if not q.co_links]
    add("cie_mapping", not unmapped, "Every CIE question mapped to a CO", ", ".join(unmapped[:8]))
    mapped_cos = {l.co_id for a in cie for q in a.questions for l in q.co_links}
    no_cie = [c.code for c in cos if c.id not in mapped_cos]
    add("cie_cos", not no_cie, "Every CO assessed in CIE", ("Not assessed: " + ", ".join(no_cie)) if no_cie else "", "warning")

    over = db.execute(
        select(Assessment.name, func.count()).join(AssessmentQuestion, AssessmentQuestion.assessment_id == Assessment.id)
        .join(StudentMark, StudentMark.question_id == AssessmentQuestion.id)
        .where(Assessment.offering_id == off.id, StudentMark.marks > AssessmentQuestion.max_marks)
        .group_by(Assessment.name).order_by(Assessment.name)).all()
    add("marks_range", not over, "Marks within question maximum",
        "Above the maximum: " + ", ".join(f"{n} in {name}" for name, n in over) if over else "", "warning")

    if off.see_mode == "co_wise":
        n_see = db.scalar(select(func.count(func.distinct(SeeCoScore.student_id))).where(SeeCoScore.offering_id == off.id)) or 0
        add("see", n_see > 0, "SEE CO-wise data uploaded", f"{n_see} of {students} students", "warning")
        add("see_complete", n_see >= students and students > 0, "SEE data for every student", f"{n_see} of {students}", "warning")
    else:
        see = db.scalars(select(Assessment).where(Assessment.offering_id == off.id, Assessment.component == "SEE")).all()
        qids = [q.id for a in see for q in a.questions]
        n = db.scalar(select(func.count(func.distinct(StudentMark.student_id))).where(StudentMark.question_id.in_(qids or [0]))) or 0
        add("see", bool(see) and n > 0, "SEE question-wise marks uploaded", f"{n} of {students} students", "warning")
        add("see_submitted", see and all(a.status == "submitted" for a in see), "SEE paper submitted", "", "warning")

    survey = db.scalar(select(CesSurvey).where(CesSurvey.offering_id == off.id))
    if survey:
        ids = [i.id for i in survey.items]
        resp = db.scalar(select(func.count(func.distinct(CesResponse.student_id))).where(CesResponse.item_id.in_(ids or [0]))) or 0
        unm = [str(i.number) for i in survey.items if not i.co_links]
        add("ces", resp > 0, "CES responses uploaded", f"{resp} of {students} students responded", "warning")
        add("ces_mapping", survey.items and not unm, "CES items mapped to COs", ("Unmapped items: " + ", ".join(unm)) if unm else "", "warning")
    else:
        add("ces", False, "CES survey configured", "No survey yet", "warning")

    po_maps = db.scalar(select(func.count()).select_from(CoPoMapping).where(CoPoMapping.co_id.in_([c.id for c in cos] or [0]))) or 0
    add("copo", po_maps > 0, "CO-PO articulation matrix", f"{po_maps} mapped cells", "warning")

    errors = sum(1 for c in checks if c["level"] == "error")
    warnings = sum(1 for c in checks if c["level"] == "warning")
    done = sum(1 for c in checks if c["ok"])
    return {"checks": checks, "errors": errors, "warnings": warnings, "can_calculate": errors == 0,
            "complete": errors == 0 and warnings == 0, "percent": round(done / len(checks) * 100) if checks else 0}
