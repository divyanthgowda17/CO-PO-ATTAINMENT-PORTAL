"""Departments, programs, academic years, semesters and program outcomes."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.database import get_db
from app.models import AcademicYear, Department, Program, ProgramOutcome, Semester, User
from app.schemas.academic import (
    AcademicYearIn, AcademicYearOut, DepartmentIn, DepartmentOut, ProgramIn, ProgramOut, SemesterIn, SemesterOut,
)
from app.schemas.assessment import PoIn, PoOut
from app.services.audit import audit

router = APIRouter(tags=["organisation"])


def _commit(db: Session, what: str):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, f"{what} conflicts with an existing record or is still referenced")


# ---- departments
@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.scalars(select(Department).order_by(Department.code)).all()


@router.post("/departments", response_model=DepartmentOut, status_code=201)
def create_department(body: DepartmentIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    d = Department(code=body.code.strip().upper(), name=body.name.strip())
    db.add(d)
    _commit(db, "Department")
    audit(db, admin, "department.created", "department", d.id, code=d.code)
    db.commit()
    return d


@router.put("/departments/{dept_id}", response_model=DepartmentOut)
def update_department(dept_id: int, body: DepartmentIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    d = db.get(Department, dept_id) or _404("Department")
    d.code, d.name = body.code.strip().upper(), body.name.strip()
    audit(db, admin, "department.updated", "department", d.id)
    _commit(db, "Department")
    return d


# ---- programs
@router.get("/programs", response_model=list[ProgramOut])
def list_programs(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.scalars(select(Program).order_by(Program.code)).all()


@router.post("/programs", response_model=ProgramOut, status_code=201)
def create_program(body: ProgramIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    if not db.get(Department, body.department_id):
        raise HTTPException(422, "Department not found")
    p = Program(code=body.code.strip().upper(), name=body.name.strip(), department_id=body.department_id)
    db.add(p)
    _commit(db, "Program")
    audit(db, admin, "program.created", "program", p.id, code=p.code)
    db.commit()
    return p


# ---- program outcomes
@router.get("/programs/{program_id}/outcomes", response_model=list[PoOut])
def list_pos(program_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.scalars(select(ProgramOutcome).where(ProgramOutcome.program_id == program_id)
                      .order_by(ProgramOutcome.kind, ProgramOutcome.order)).all()


@router.post("/programs/{program_id}/outcomes", response_model=PoOut, status_code=201)
def create_po(program_id: int, body: PoIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    if not db.get(Program, program_id):
        raise HTTPException(404, "Program not found")
    po = ProgramOutcome(program_id=program_id, **body.model_dump())
    db.add(po)
    _commit(db, "Program outcome")
    audit(db, admin, "po.created", "program_outcome", po.id, code=po.code)
    db.commit()
    return po


@router.put("/program-outcomes/{po_id}", response_model=PoOut)
def update_po(po_id: int, body: PoIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    po = db.get(ProgramOutcome, po_id) or _404("Program outcome")
    for k, v in body.model_dump().items():
        setattr(po, k, v)
    audit(db, admin, "po.updated", "program_outcome", po.id)
    _commit(db, "Program outcome")
    return po


@router.delete("/program-outcomes/{po_id}", status_code=204)
def delete_po(po_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    po = db.get(ProgramOutcome, po_id) or _404("Program outcome")
    audit(db, admin, "po.deleted", "program_outcome", po.id, code=po.code)
    db.delete(po)
    _commit(db, "Program outcome")


# ---- academic years & semesters
@router.get("/academic-years", response_model=list[AcademicYearOut])
def list_years(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.scalars(select(AcademicYear).order_by(AcademicYear.label.desc())).all()


@router.post("/academic-years", response_model=AcademicYearOut, status_code=201)
def create_year(body: AcademicYearIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    if body.start_date and body.end_date and body.end_date <= body.start_date:
        raise HTTPException(422, "End date must be after start date")
    if body.is_current:
        db.execute(update(AcademicYear).values(is_current=False))
    y = AcademicYear(**body.model_dump())
    db.add(y)
    _commit(db, "Academic year")
    audit(db, admin, "academic_year.created", "academic_year", y.id, label=y.label)
    db.commit()
    return y


@router.get("/semesters", response_model=list[SemesterOut])
def list_semesters(academic_year_id: int | None = None, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    q = select(Semester).join(AcademicYear).order_by(AcademicYear.label.desc(), Semester.number)
    if academic_year_id:
        q = q.where(Semester.academic_year_id == academic_year_id)
    return [SemesterOut(id=s.id, academic_year_id=s.academic_year_id, number=s.number, label=s.label,
                        academic_year_label=s.academic_year.label) for s in db.scalars(q)]


@router.post("/semesters", response_model=SemesterOut, status_code=201)
def create_semester(body: SemesterIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    y = db.get(AcademicYear, body.academic_year_id)
    if not y:
        raise HTTPException(422, "Academic year not found")
    s = Semester(**body.model_dump())
    db.add(s)
    _commit(db, "Semester")
    audit(db, admin, "semester.created", "semester", s.id, label=s.label, year=y.label)
    db.commit()
    return SemesterOut(id=s.id, academic_year_id=s.academic_year_id, number=s.number, label=s.label,
                       academic_year_label=y.label)


def _404(what: str):
    raise HTTPException(404, f"{what} not found")
