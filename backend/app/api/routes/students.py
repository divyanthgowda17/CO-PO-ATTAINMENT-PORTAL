from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.database import get_db
from app.models import Course, CourseOffering, Enrolment, Program, Student, User
from app.schemas.academic import StudentIn, StudentOut, StudentUpdate
from app.services.audit import audit

router = APIRouter(tags=["students"])


@router.get("/students")
def list_students(search: str | None = None, program_id: int | None = None, batch_year: int | None = None,
                  section: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=500),
                  db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role == "faculty":
        raise HTTPException(403, "Faculty see students through their course rosters")
    q = select(Student)
    if user.role == "coordinator":
        q = q.join(Program).where(Program.department_id == user.department_id)
    if search:
        like = f"%{search.strip()}%"
        q = q.where(or_(Student.usn.ilike(like), Student.full_name.ilike(like)))
    if program_id:
        q = q.where(Student.program_id == program_id)
    if batch_year:
        q = q.where(Student.batch_year == batch_year)
    if section:
        q = q.where(Student.section == section.upper())
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    items = db.scalars(q.order_by(Student.usn).offset((page - 1) * page_size).limit(page_size)).all()
    return {"total": total, "page": page, "page_size": page_size,
            "items": [StudentOut.model_validate(s).model_dump() for s in items]}


@router.post("/students", response_model=StudentOut, status_code=201)
def create_student(body: StudentIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    if not db.get(Program, body.program_id):
        raise HTTPException(422, "Program not found")
    s = Student(**body.model_dump())
    db.add(s)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, f"USN {body.usn} already exists")
    audit(db, admin, "student.created", "student", s.id, usn=s.usn)
    db.commit()
    return s


@router.patch("/students/{student_id}", response_model=StudentOut)
def update_student(student_id: int, body: StudentUpdate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    s = db.get(Student, student_id)
    if not s:
        raise HTTPException(404, "Student not found")
    data = body.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(s, k, v)
    audit(db, admin, "student.updated", "student", s.id, usn=s.usn, fields=sorted(data))
    db.commit()
    return s


@router.get("/students/{student_id}/enrolments")
def student_enrolments(student_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    rows = db.execute(select(Enrolment, CourseOffering, Course).join(CourseOffering, Enrolment.offering_id == CourseOffering.id)
                      .join(Course).where(Enrolment.student_id == student_id)).all()
    return [{"enrolment_id": e.id, "offering_id": o.id, "course_code": c.code, "course_title": c.title,
             "section": o.section, "registration_type": e.registration_type, "eligibility": e.eligibility}
            for e, o, c in rows]
