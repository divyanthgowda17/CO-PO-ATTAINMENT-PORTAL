"""Courses, offerings, faculty assignment, enrolment, course outcomes and the CO-PO matrix."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import (
    can_edit_offering, get_current_user, get_offering_for_edit, get_offering_for_view, require_admin,
)
from app.core.database import get_db
from app.models import (
    AcademicYear, CalculationConfig, CoPoMapping, Course, CourseOffering, CourseOutcome, Department, Enrolment,
    FacultyAssignment, Program, ProgramOutcome, Semester, Student, User,
)
from app.schemas.academic import (
    AssignmentIn, CourseIn, CourseOut, EnrolmentIn, EnrolmentOut, EnrolmentUpdate, OfferingIn, OfferingOut,
    OfferingUpdate,
)
from app.schemas.assessment import CoIn, CoOut, CoUpdate, MatrixUpdate
from app.services.audit import audit
from app.services.config_service import get_params_for_offering

router = APIRouter(tags=["courses"])


# ------------------------------------------------------------------ courses
@router.get("/courses", response_model=list[CourseOut])
def list_courses(department_id: int | None = None, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = select(Course).order_by(Course.code)
    if department_id:
        q = q.where(Course.department_id == department_id)
    if user.role == "coordinator":
        q = q.where(Course.department_id == user.department_id)
    return db.scalars(q).all()


@router.post("/courses", response_model=CourseOut, status_code=201)
def create_course(body: CourseIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    prog = db.get(Program, body.program_id)
    if not db.get(Department, body.department_id) or not prog:
        raise HTTPException(422, "Department or program not found")
    c = Course(**{**body.model_dump(), "code": body.code.strip().upper()})
    db.add(c)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, f"{c.code} {c.title} already exists")
    audit(db, admin, "course.created", "course", c.id, code=c.code, course_type=c.course_type)
    db.commit()
    return c


@router.put("/courses/{course_id}", response_model=CourseOut)
def update_course(course_id: int, body: CourseIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    c = db.get(Course, course_id)
    if not c:
        raise HTTPException(404, "Course not found")
    for k, v in body.model_dump().items():
        setattr(c, k, v)
    c.code = c.code.strip().upper()
    audit(db, admin, "course.updated", "course", c.id, code=c.code)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Another course has the same code and title")
    return c


# ------------------------------------------------------------------ offerings
def offering_out(db: Session, off: CourseOffering, user: User | None = None) -> OfferingOut:
    sem = off.semester
    students = db.scalar(select(func.count()).select_from(Enrolment).where(Enrolment.offering_id == off.id)) or 0
    cos = db.scalar(select(func.count()).select_from(CourseOutcome).where(CourseOutcome.offering_id == off.id)) or 0
    return OfferingOut(
        id=off.id, course_id=off.course_id, course_code=off.course.code, course_title=off.course.title,
        course_type=off.course.course_type, department_id=off.course.department_id,
        department_code=off.course.department.code, program_id=off.course.program_id,
        semester_id=sem.id, semester_label=sem.label, semester_number=sem.number,
        academic_year_id=sem.academic_year_id, academic_year=sem.academic_year.label, section=off.section,
        batch_label=off.batch_label, status=off.status, see_mode=off.see_mode,
        calculation_config_id=off.calculation_config_id, notes=off.notes,
        faculty=[{"id": a.id, "user_id": a.user_id, "role": a.role, "user_name": a.user.full_name,
                  "user_email": a.user.email} for a in off.assignments],
        student_count=students, co_count=cos,
        can_edit=bool(user and can_edit_offering(db, user, off)),
    )


def visible_offerings_query(user: User):
    q = (select(CourseOffering).join(Course).join(Semester).join(AcademicYear)
         .order_by(AcademicYear.label.desc(), Semester.number, Course.code, CourseOffering.section))
    if user.role == "coordinator":
        q = q.where(Course.department_id == user.department_id)
    elif user.role == "faculty":
        q = q.where(CourseOffering.id.in_(select(FacultyAssignment.offering_id).where(FacultyAssignment.user_id == user.id)))
    return q


@router.get("/offerings", response_model=list[OfferingOut])
def list_offerings(academic_year_id: int | None = None, semester_id: int | None = None,
                   department_id: int | None = None, course_type: str | None = None, faculty_id: int | None = None,
                   db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = visible_offerings_query(user)
    if academic_year_id:
        q = q.where(Semester.academic_year_id == academic_year_id)
    if semester_id:
        q = q.where(CourseOffering.semester_id == semester_id)
    if department_id:
        q = q.where(Course.department_id == department_id)
    if course_type:
        q = q.where(Course.course_type == course_type)
    if faculty_id:
        q = q.where(CourseOffering.id.in_(select(FacultyAssignment.offering_id).where(FacultyAssignment.user_id == faculty_id)))
    return [offering_out(db, o, user) for o in db.scalars(q)]


@router.post("/offerings", response_model=OfferingOut, status_code=201)
def create_offering(body: OfferingIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    if not db.get(Course, body.course_id) or not db.get(Semester, body.semester_id):
        raise HTTPException(422, "Course or semester not found")
    if body.calculation_config_id and not db.get(CalculationConfig, body.calculation_config_id):
        raise HTTPException(422, "Calculation configuration not found")
    off = CourseOffering(**{**body.model_dump(), "section": body.section.strip().upper()})
    db.add(off)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This course already has an offering for that semester and section")
    audit(db, admin, "offering.created", "offering", off.id, offering_id=off.id, course_id=off.course_id)
    db.commit()
    db.refresh(off)
    return offering_out(db, off, admin)


@router.get("/offerings/{offering_id}", response_model=OfferingOut)
def get_offering(offering_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return offering_out(db, get_offering_for_view(offering_id, db, user), user)


@router.patch("/offerings/{offering_id}", response_model=OfferingOut)
def update_offering(offering_id: int, body: OfferingUpdate, db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    data = body.model_dump(exclude_unset=True)
    if user.role == "admin":
        off = get_offering_for_view(offering_id, db, user)
    else:
        if {"status", "calculation_config_id"} & data.keys():
            raise HTTPException(403, "Only an administrator can change status or calculation rules")
        off = get_offering_for_edit(offering_id, db, user)
    if data.get("calculation_config_id") and not db.get(CalculationConfig, data["calculation_config_id"]):
        raise HTTPException(422, "Calculation configuration not found")
    for k, v in data.items():
        setattr(off, k, v)
    audit(db, user, "offering.updated", "offering", off.id, offering_id=off.id, changes=data)
    db.commit()
    return offering_out(db, off, user)


@router.post("/offerings/{offering_id}/faculty", response_model=OfferingOut, status_code=201)
def assign_faculty(offering_id: int, body: AssignmentIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    off = get_offering_for_view(offering_id, db, admin)
    fac = db.get(User, body.user_id)
    if not fac or fac.role != "faculty" or not fac.is_active:
        raise HTTPException(422, "Selected user is not an active faculty member")
    db.add(FacultyAssignment(offering_id=off.id, user_id=fac.id, role=body.role))
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This faculty member is already assigned")
    audit(db, admin, "offering.faculty_assigned", "offering", off.id, offering_id=off.id, faculty=fac.email, role=body.role)
    db.commit()
    db.refresh(off)
    return offering_out(db, off, admin)


@router.delete("/offerings/{offering_id}/faculty/{assignment_id}", status_code=204)
def unassign_faculty(offering_id: int, assignment_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    a = db.get(FacultyAssignment, assignment_id)
    if not a or a.offering_id != offering_id:
        raise HTTPException(404, "Assignment not found")
    audit(db, admin, "offering.faculty_unassigned", "offering", offering_id, offering_id=offering_id, user_id=a.user_id)
    db.delete(a)
    db.commit()


# ------------------------------------------------------------------ enrolment
@router.get("/offerings/{offering_id}/enrolments", response_model=list[EnrolmentOut])
def list_enrolments(offering_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    get_offering_for_view(offering_id, db, user)
    rows = db.execute(select(Enrolment, Student).join(Student).where(Enrolment.offering_id == offering_id)
                      .order_by(Student.usn)).all()
    return [EnrolmentOut(id=e.id, student_id=s.id, usn=s.usn, full_name=s.full_name,
                         registration_type=e.registration_type, eligibility=e.eligibility) for e, s in rows]


@router.post("/offerings/{offering_id}/enrolments", status_code=201)
def enrol_students(offering_id: int, body: EnrolmentIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    off = get_offering_for_view(offering_id, db, admin)
    is_elective = off.course.course_type == "elective"
    reg = "elective" if is_elective else body.registration_type
    if is_elective and body.registration_type != "elective":
        raise HTTPException(422, "Elective offerings accept only elective registrations")
    existing = set(db.scalars(select(Enrolment.student_id).where(Enrolment.offering_id == off.id)))
    added, skipped, missing = 0, [], []
    for sid in dict.fromkeys(body.student_ids):
        st = db.get(Student, sid)
        if not st:
            missing.append(sid)
            continue
        if sid in existing:
            skipped.append(st.usn)
            continue
        db.add(Enrolment(offering_id=off.id, student_id=sid, registration_type=reg))
        added += 1
    if missing:
        db.rollback()
        raise HTTPException(422, f"Unknown student ids: {missing}")
    audit(db, admin, "enrolment.added", "offering", off.id, offering_id=off.id, added=added, already_enrolled=len(skipped))
    db.commit()
    return {"added": added, "already_enrolled": skipped}


@router.patch("/offerings/{offering_id}/enrolments/{enrolment_id}", response_model=EnrolmentOut)
def update_enrolment(offering_id: int, enrolment_id: int, body: EnrolmentUpdate, db: Session = Depends(get_db),
                     user: User = Depends(get_current_user)):
    off = get_offering_for_edit(offering_id, db, user)
    e = db.get(Enrolment, enrolment_id)
    if not e or e.offering_id != off.id:
        raise HTTPException(404, "Enrolment not found")
    data = body.model_dump(exclude_unset=True)
    if "registration_type" in data and user.role != "admin":
        raise HTTPException(403, "Only an administrator can change registration type")
    if data.get("registration_type") == "regular" and off.course.course_type == "elective":
        raise HTTPException(422, "Elective offerings accept only elective registrations")
    for k, v in data.items():
        setattr(e, k, v)
    audit(db, user, "enrolment.updated", "enrolment", e.id, offering_id=off.id, usn=e.student.usn, changes=data)
    db.commit()
    s = e.student
    return EnrolmentOut(id=e.id, student_id=s.id, usn=s.usn, full_name=s.full_name,
                        registration_type=e.registration_type, eligibility=e.eligibility)


@router.delete("/offerings/{offering_id}/enrolments/{enrolment_id}", status_code=204)
def remove_enrolment(offering_id: int, enrolment_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    e = db.get(Enrolment, enrolment_id)
    if not e or e.offering_id != offering_id:
        raise HTTPException(404, "Enrolment not found")
    audit(db, admin, "enrolment.removed", "enrolment", e.id, offering_id=offering_id, usn=e.student.usn)
    db.delete(e)
    db.commit()


# ------------------------------------------------------------------ course outcomes
@router.get("/offerings/{offering_id}/cos", response_model=list[CoOut])
def list_cos(offering_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return get_offering_for_view(offering_id, db, user).outcomes


@router.post("/offerings/{offering_id}/cos", response_model=CoOut, status_code=201)
def create_co(offering_id: int, body: CoIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    off = get_offering_for_edit(offering_id, db, user)
    co = CourseOutcome(offering_id=off.id, **body.model_dump())
    db.add(co)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, f"{body.code} already exists for this offering")
    audit(db, user, "co.created", "course_outcome", co.id, offering_id=off.id, code=co.code)
    db.commit()
    return co


@router.patch("/cos/{co_id}", response_model=CoOut)
def update_co(co_id: int, body: CoUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    co = db.get(CourseOutcome, co_id)
    if not co:
        raise HTTPException(404, "Course outcome not found")
    get_offering_for_edit(co.offering_id, db, user)
    data = body.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(co, k, v)
    audit(db, user, "co.updated", "course_outcome", co.id, offering_id=co.offering_id, code=co.code, changes=data)
    db.commit()
    return co


@router.delete("/cos/{co_id}", status_code=204)
def delete_co(co_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    co = db.get(CourseOutcome, co_id)
    if not co:
        raise HTTPException(404, "Course outcome not found")
    get_offering_for_edit(co.offering_id, db, user)
    audit(db, user, "co.deleted", "course_outcome", co.id, offering_id=co.offering_id, code=co.code)
    db.delete(co)
    db.commit()


# ------------------------------------------------------------------ CO-PO matrix
@router.get("/offerings/{offering_id}/matrix")
def get_matrix(offering_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    off = get_offering_for_view(offering_id, db, user)
    params, cfg = get_params_for_offering(db, off)
    pos = db.scalars(select(ProgramOutcome).where(ProgramOutcome.program_id == off.course.program_id)
                     .order_by(ProgramOutcome.kind, ProgramOutcome.order)).all()
    cos = off.outcomes
    maps = db.scalars(select(CoPoMapping).where(CoPoMapping.co_id.in_([c.id for c in cos]))).all() if cos else []
    warnings = []
    mapped = {m.co_id for m in maps}
    if cos and pos and not mapped:
        warnings.append("No CO–PO levels entered yet. PO attainment is calculated once they are filled in and saved.")
    else:
        warnings += [f"{c.code} is not mapped to any PO" for c in cos if c.id not in mapped]
    if not pos:
        warnings.append("The program has no program outcomes defined yet")
    return {
        "cos": [{"id": c.id, "code": c.code, "description": c.description} for c in cos],
        "pos": [{"id": p.id, "code": p.code, "title": p.title, "kind": p.kind} for p in pos],
        "cells": [{"co_id": m.co_id, "po_id": m.po_id, "level": m.level} for m in maps],
        "allowed_levels": params.po.allowed_levels, "config_label": cfg_label(cfg), "warnings": warnings,
    }


def cfg_label(cfg):
    return f"{cfg.name} v{cfg.version} ({cfg.status})" if cfg else "Built-in default rules"


@router.put("/offerings/{offering_id}/matrix")
def save_matrix(offering_id: int, body: MatrixUpdate, request: Request, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    off = get_offering_for_edit(offering_id, db, user)
    params, _ = get_params_for_offering(db, off)
    allowed = set(params.po.allowed_levels)
    co_ids = {c.id for c in off.outcomes}
    po_ids = set(db.scalars(select(ProgramOutcome.id).where(ProgramOutcome.program_id == off.course.program_id)))
    errors = []
    for cell in body.cells:
        if cell.co_id not in co_ids:
            errors.append(f"CO id {cell.co_id} does not belong to this offering")
        if cell.po_id not in po_ids:
            errors.append(f"PO id {cell.po_id} does not belong to this program")
        if cell.level is not None and cell.level not in allowed:
            errors.append(f"Level {cell.level} is not allowed (allowed: {sorted(allowed)})")
    if errors:
        raise HTTPException(422, {"message": "Invalid matrix", "errors": errors})
    existing = {(m.co_id, m.po_id): m for m in
                db.scalars(select(CoPoMapping).where(CoPoMapping.co_id.in_(co_ids or [0])))}
    changed = 0
    for cell in body.cells:
        m = existing.get((cell.co_id, cell.po_id))
        if cell.level is None:
            if m:
                db.delete(m)
                changed += 1
        elif m:
            if m.level != cell.level:
                m.level = cell.level
                changed += 1
        else:
            db.add(CoPoMapping(co_id=cell.co_id, po_id=cell.po_id, level=cell.level))
            changed += 1
    audit(db, user, "matrix.updated", "offering", off.id, offering_id=off.id, changed_cells=changed,
          ip=request.client.host if request.client else None)
    db.commit()
    return get_matrix(offering_id, db, user)
