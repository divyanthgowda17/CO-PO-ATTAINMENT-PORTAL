"""CIE (and question-wise SEE) assessments, questions with CO mapping, and marks entry."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import (
    get_assessment_for_edit, get_assessment_for_view, get_current_user, get_offering_for_edit,
    get_offering_for_view, require_admin,
)
from app.core.database import get_db
from app.models import (
    Assessment, AssessmentAttendance, AssessmentQuestion, CourseOutcome, Enrolment, QuestionCoMapping, Student,
    StudentMark, User,
)
from app.schemas.assessment import (
    AssessmentIn, AssessmentOut, AssessmentUpdate, MarksSave, QuestionOut, QuestionsReplace,
)
from app.services.audit import audit

router = APIRouter(tags=["assessments"])


def roster(db: Session, offering_id: int) -> list[tuple[Student, Enrolment]]:
    return db.execute(select(Student, Enrolment).join(Enrolment, Enrolment.student_id == Student.id)
                      .where(Enrolment.offering_id == offering_id).order_by(Student.usn)).all()


def structure_issues(a: Assessment) -> list[str]:
    issues = []
    if not a.questions:
        issues.append("No questions configured")
        return issues
    total = round(sum(q.max_marks for q in a.questions), 4)
    if total != round(a.max_marks, 4):
        issues.append(f"Question maxima add up to {total:g} but the assessment maximum is {a.max_marks:g}")
    unmapped = [q.label for q in a.questions if not q.co_links]
    if unmapped:
        issues.append("Questions without a CO mapping: " + ", ".join(unmapped))
    return issues


def progress(db: Session, a: Assessment) -> dict:
    students = roster(db, a.offering_id)
    active = [s for s, e in students if e.eligibility != "withdrawn"]
    att = {r.student_id: r.status for r in db.scalars(select(AssessmentAttendance).where(AssessmentAttendance.assessment_id == a.id))}
    present = [s for s in active if att.get(s.id, "present") == "present"]
    qids = [q.id for q in a.questions]
    entered = 0
    if qids and present:
        rows = db.execute(select(StudentMark.student_id, StudentMark.question_id).where(
            StudentMark.question_id.in_(qids), StudentMark.marks.is_not(None))).all()
        present_ids = {s.id for s in present}
        entered = sum(1 for sid, _ in rows if sid in present_ids)
    required = len(present) * len(qids)
    return {"students": len(active), "present": len(present),
            "absent": sum(1 for s in active if att.get(s.id) == "absent"),
            "exempt": sum(1 for s in active if att.get(s.id) == "exempt"),
            "entered_cells": entered, "required_cells": required,
            "percent_complete": round(entered / required * 100, 1) if required else 0.0}


def assessment_out(db: Session, a: Assessment) -> AssessmentOut:
    return AssessmentOut(
        id=a.id, offering_id=a.offering_id, name=a.name, component=a.component, assessment_type=a.assessment_type,
        max_marks=a.max_marks, assessment_date=a.assessment_date, include_in_attainment=a.include_in_attainment,
        order=a.order, scale_factor=a.scale_factor,
        best_of_group=a.best_of_group, best_of_count=a.best_of_count, status=a.status, submitted_at=a.submitted_at.isoformat() if a.submitted_at else None,
        questions=[QuestionOut(id=q.id, label=q.label, max_marks=q.max_marks, order=q.order,
                               co_ids=[l.co_id for l in q.co_links], co_codes=[l.co.code for l in q.co_links],
                               co_shares=[l.share for l in q.co_links] if q.co_links and all(l.share is not None for l in q.co_links) else None)
                   for q in a.questions],
        question_total=sum(q.max_marks for q in a.questions), validation=structure_issues(a), progress=progress(db, a))


@router.get("/offerings/{offering_id}/assessments", response_model=list[AssessmentOut])
def list_assessments(offering_id: int, component: str | None = None, db: Session = Depends(get_db),
                     user: User = Depends(get_current_user)):
    get_offering_for_view(offering_id, db, user)
    q = select(Assessment).where(Assessment.offering_id == offering_id).order_by(Assessment.order, Assessment.id)
    if component:
        q = q.where(Assessment.component == component.upper())
    return [assessment_out(db, a) for a in db.scalars(q)]


@router.post("/offerings/{offering_id}/assessments", response_model=AssessmentOut, status_code=201)
def create_assessment(offering_id: int, body: AssessmentIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    off = get_offering_for_edit(offering_id, db, user)
    if body.component == "SEE" and off.see_mode != "question_wise":
        raise HTTPException(422, "Question-wise SEE papers can only be added when the offering's SEE mode is 'question_wise'")
    a = Assessment(offering_id=off.id, **body.model_dump())
    db.add(a)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, f"An assessment named '{body.name}' already exists in this offering")
    audit(db, user, "assessment.created", "assessment", a.id, offering_id=off.id, name=a.name, component=a.component)
    db.commit()
    return assessment_out(db, a)


@router.get("/assessments/{assessment_id}", response_model=AssessmentOut)
def get_assessment(assessment_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return assessment_out(db, get_assessment_for_view(assessment_id, db, user))


def _require_draft(a: Assessment):
    if a.status != "draft":
        raise HTTPException(409, "This assessment has been submitted. An administrator must reopen it before changes.")


@router.patch("/assessments/{assessment_id}", response_model=AssessmentOut)
def update_assessment(assessment_id: int, body: AssessmentUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    a = get_assessment_for_edit(assessment_id, db, user)
    _require_draft(a)
    data = body.model_dump(exclude_unset=True)
    if data.get("scale_factor", 1) is None:
        data["scale_factor"] = 1
    for k, v in data.items():
        setattr(a, k, v)
    audit(db, user, "assessment.updated", "assessment", a.id, offering_id=a.offering_id, changes={k: str(v) for k, v in data.items()})
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Another assessment already uses that name")
    return assessment_out(db, a)


@router.delete("/assessments/{assessment_id}", status_code=204)
def delete_assessment(assessment_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    a = get_assessment_for_edit(assessment_id, db, user)
    _require_draft(a)
    audit(db, user, "assessment.deleted", "assessment", a.id, offering_id=a.offering_id, name=a.name)
    db.delete(a)
    db.commit()


@router.put("/assessments/{assessment_id}/questions", response_model=AssessmentOut)
def replace_questions(assessment_id: int, body: QuestionsReplace, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Replace the question paper structure. Existing questions are matched by label so their marks are kept."""
    a = get_assessment_for_edit(assessment_id, db, user)
    _require_draft(a)
    valid_cos = {c.id for c in db.scalars(select(CourseOutcome).where(CourseOutcome.offering_id == a.offering_id))}
    bad = sorted({cid for q in body.questions for cid in q.co_ids if cid not in valid_cos})
    if bad:
        raise HTTPException(422, f"CO ids {bad} do not belong to this offering")
    by_label = {q.label.strip().lower(): q for q in a.questions}
    keep, reduced = set(), set()
    removed_with_marks = []
    for i, qin in enumerate(body.questions):
        key = qin.label.strip().lower()
        q = by_label.get(key)
        if q is None:
            q = AssessmentQuestion(assessment=a, label=qin.label.strip(), max_marks=qin.max_marks, order=i)
            db.add(q)
        else:
            if qin.max_marks < q.max_marks:
                reduced.add(key)
            q.max_marks, q.order, q.label = qin.max_marks, i, qin.label.strip()
        keep.add(key)
        shares = dict(zip(qin.co_ids, qin.co_shares)) if qin.co_shares else {}
        # Keep existing links: replacing them would insert the new row before the old one is deleted.
        links = {l.co_id: l for l in q.co_links}
        q.co_links = [links.get(cid) or QuestionCoMapping(co_id=cid) for cid in dict.fromkeys(qin.co_ids)]
        for link in q.co_links:
            link.share = shares.get(link.co_id)
    db.flush()
    for key, q in by_label.items():
        if key not in keep:
            if db.scalar(select(StudentMark.id).where(StudentMark.question_id == q.id, StudentMark.marks.is_not(None)).limit(1)):
                removed_with_marks.append(q.label)
            a.questions.remove(q)
            db.delete(q)
    # Marks above a reduced maximum are not silently clipped: reject.
    for q in (x for x in a.questions if x.label.strip().lower() in reduced):
        over = db.scalar(select(StudentMark.id).where(StudentMark.question_id == q.id, StudentMark.marks > q.max_marks).limit(1))
        if over:
            db.rollback()
            raise HTTPException(422, f"Question {q.label}: existing marks exceed the new maximum {q.max_marks:g}")
    audit(db, user, "assessment.questions_configured", "assessment", a.id, offering_id=a.offering_id,
          questions=[{"label": q.label, "max": q.max_marks, "cos": q.co_ids} for q in body.questions],
          removed_questions_with_marks=removed_with_marks)
    db.commit()
    db.refresh(a)
    return assessment_out(db, a)


# ------------------------------------------------------------------ marks
@router.get("/assessments/{assessment_id}/marks")
def get_marks(assessment_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    a = get_assessment_for_view(assessment_id, db, user)
    students = roster(db, a.offering_id)
    qids = [q.id for q in a.questions]
    marks = db.scalars(select(StudentMark).where(StudentMark.question_id.in_(qids or [0]))).all()
    att = {r.student_id: r for r in db.scalars(select(AssessmentAttendance).where(AssessmentAttendance.assessment_id == a.id))}
    grid: dict[int, dict[str, float | None]] = {}
    for m in marks:
        grid.setdefault(m.student_id, {})[str(m.question_id)] = m.marks
    rows = []
    for s, e in students:
        sm = grid.get(s.id, {})
        status = att[s.id].status if s.id in att else "present"
        vals = [sm.get(str(q)) for q in qids]
        missing = status == "present" and any(v is None for v in vals)
        rows.append({"student_id": s.id, "usn": s.usn, "name": s.full_name, "eligibility": e.eligibility,
                     "attendance": status, "remark": att[s.id].remark if s.id in att else None,
                     "marks": {str(q): sm.get(str(q)) for q in qids},
                     "total": round(sum(v for v in vals if v is not None), 2) if status == "present" else None,
                     "missing": missing})
    return {"assessment": assessment_out(db, a).model_dump(), "rows": rows}


@router.put("/assessments/{assessment_id}/marks")
def save_marks(assessment_id: int, body: MarksSave, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Saves marks and attendance atomically. Any invalid entry rejects the whole save with every error listed."""
    a = get_assessment_for_edit(assessment_id, db, user)
    _require_draft(a)
    errors = save_marks_entries(db, a, body, user)
    if errors:
        db.rollback()
        raise HTTPException(422, {"message": f"{len(errors)} entries are invalid; nothing was saved.", "errors": errors})
    audit(db, user, "marks.saved", "assessment", a.id, offering_id=a.offering_id,
          mark_cells=len(body.marks), attendance_rows=len(body.attendance))
    db.commit()
    return get_marks(assessment_id, db, user)


def save_marks_entries(db: Session, a: Assessment, body: MarksSave, user: User) -> list[dict]:
    qmap = {q.id: q for q in a.questions}
    enrolled = {s.id: s for s, _ in roster(db, a.offering_id)}
    errors = []
    seen = set()
    for i, m in enumerate(body.marks):
        q = qmap.get(m.question_id)
        st = enrolled.get(m.student_id)
        if (m.student_id, m.question_id) in seen:
            errors.append({"index": i, "student_id": m.student_id, "question_id": m.question_id, "error": "Duplicate entry in request"})
            continue
        seen.add((m.student_id, m.question_id))
        if st is None:
            errors.append({"index": i, "student_id": m.student_id, "question_id": m.question_id, "error": "Student is not enrolled in this offering"})
            continue
        if q is None:
            errors.append({"index": i, "student_id": m.student_id, "question_id": m.question_id, "error": "Question does not belong to this assessment"})
            continue
        if m.marks is not None and (m.marks < 0 or m.marks > q.max_marks):
            errors.append({"index": i, "student_id": m.student_id, "question_id": m.question_id, "usn": st.usn,
                           "question": q.label, "error": f"Marks {m.marks:g} outside 0-{q.max_marks:g}"})
    for i, at in enumerate(body.attendance):
        if at.student_id not in enrolled:
            errors.append({"index": i, "student_id": at.student_id, "error": "Student is not enrolled (attendance)"})
    if errors:
        return errors
    existing = {(m.student_id, m.question_id): m for m in
                db.scalars(select(StudentMark).where(StudentMark.question_id.in_(list(qmap) or [0])))}
    for m in body.marks:
        row = existing.get((m.student_id, m.question_id))
        if row:
            row.marks = m.marks
            row.updated_by_id = user.id
        else:
            db.add(StudentMark(question_id=m.question_id, student_id=m.student_id, marks=m.marks, updated_by_id=user.id))
    att_existing = {r.student_id: r for r in db.scalars(select(AssessmentAttendance).where(AssessmentAttendance.assessment_id == a.id))}
    for at in body.attendance:
        row = att_existing.get(at.student_id)
        if row:
            row.status, row.remark = at.status, at.remark
        else:
            db.add(AssessmentAttendance(assessment_id=a.id, student_id=at.student_id, status=at.status, remark=at.remark))
    return []


def completeness_issues(db: Session, a: Assessment) -> list[str]:
    issues = structure_issues(a)
    data = get_marks_rows_missing(db, a)
    if data:
        issues.append(f"{len(data)} present students have missing marks: " + ", ".join(data[:10]) + (" ..." if len(data) > 10 else ""))
    return issues


def get_marks_rows_missing(db: Session, a: Assessment) -> list[str]:
    qids = [q.id for q in a.questions]
    if not qids:
        return []
    att = {r.student_id: r.status for r in db.scalars(select(AssessmentAttendance).where(AssessmentAttendance.assessment_id == a.id))}
    have: dict[int, int] = {}
    for sid, _ in db.execute(select(StudentMark.student_id, StudentMark.question_id).where(
            StudentMark.question_id.in_(qids), StudentMark.marks.is_not(None))).all():
        have[sid] = have.get(sid, 0) + 1
    return [s.usn for s, e in roster(db, a.offering_id)
            if e.eligibility != "withdrawn" and att.get(s.id, "present") == "present" and have.get(s.id, 0) < len(qids)]


@router.post("/assessments/{assessment_id}/submit", response_model=AssessmentOut)
def submit_assessment(assessment_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    a = get_assessment_for_edit(assessment_id, db, user)
    _require_draft(a)
    issues = completeness_issues(db, a)
    if issues:
        raise HTTPException(422, {"message": "The assessment cannot be submitted yet.", "errors": issues})
    a.status = "submitted"
    a.submitted_at = datetime.now(timezone.utc)
    a.submitted_by_id = user.id
    audit(db, user, "assessment.submitted", "assessment", a.id, offering_id=a.offering_id, name=a.name)
    db.commit()
    return assessment_out(db, a)


@router.post("/assessments/{assessment_id}/reopen", response_model=AssessmentOut)
def reopen_assessment(assessment_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    a = db.get(Assessment, assessment_id)
    if not a:
        raise HTTPException(404, "Assessment not found")
    if a.status != "submitted":
        raise HTTPException(409, "Assessment is not submitted")
    a.status = "draft"
    audit(db, admin, "assessment.reopened", "assessment", a.id, offering_id=a.offering_id, name=a.name)
    db.commit()
    return assessment_out(db, a)


@router.delete("/assessments/{assessment_id}/marks", status_code=204)
def clear_marks(assessment_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    a = get_assessment_for_edit(assessment_id, db, user)
    _require_draft(a)
    qids = [q.id for q in a.questions]
    db.execute(delete(StudentMark).where(StudentMark.question_id.in_(qids or [0])))
    db.execute(delete(AssessmentAttendance).where(AssessmentAttendance.assessment_id == a.id))
    audit(db, user, "marks.cleared", "assessment", a.id, offering_id=a.offering_id)
    db.commit()
