"""Test fixtures. Tests run against a throwaway SQLite file so they need no database server.
(The same models/migrations are exercised against PostgreSQL in Docker; see README.)"""
import os
import tempfile

_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp.name}"
os.environ["SECRET_KEY"] = "test-secret"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    AcademicYear, Course, CourseOffering, CourseOutcome, Department, Enrolment, FacultyAssignment, Program,
    ProgramOutcome, Semester, Student, User,
)

PASSWORD = "Password@123"
_HASH = hash_password(PASSWORD)  # hash once; bcrypt is deliberately slow


@pytest.fixture()
def db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    s = SessionLocal()
    yield s
    s.close()


@pytest.fixture()
def client(db):
    return TestClient(app)


def auth(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(str(user.id), user.role)}"}


@pytest.fixture()
def world(db):
    """A department with one theory course offering (4 COs, 6 students), one elective, users of every role."""
    dept = Department(code="MCA", name="Department of MCA")
    other = Department(code="CSE", name="Department of CSE")
    db.add_all([dept, other])
    db.flush()
    prog = Program(code="MCA", name="MCA", department_id=dept.id)
    db.add(prog)
    db.flush()
    users = {
        "admin": User(email="admin@t.local", full_name="Admin", hashed_password=_HASH, role="admin"),
        "faculty": User(email="fac@t.local", full_name="Faculty A", hashed_password=_HASH, role="faculty", department_id=dept.id),
        "faculty2": User(email="fac2@t.local", full_name="Faculty B", hashed_password=_HASH, role="faculty", department_id=dept.id),
        "coord": User(email="coord@t.local", full_name="Coordinator", hashed_password=_HASH, role="coordinator", department_id=dept.id),
        "coord_other": User(email="coord2@t.local", full_name="Other Coord", hashed_password=_HASH, role="coordinator", department_id=other.id),
    }
    db.add_all(users.values())
    y = AcademicYear(label="2024-25", is_current=True)
    db.add(y)
    db.flush()
    sem = Semester(academic_year_id=y.id, number=3, label="III Semester")
    db.add(sem)
    db.flush()
    course = Course(code="TST101", title="Test Course", course_type="theory", department_id=dept.id, program_id=prog.id)
    elective = Course(code="TSTE01", title="Elective", course_type="elective", department_id=dept.id, program_id=prog.id)
    db.add_all([course, elective])
    db.flush()
    off = CourseOffering(course_id=course.id, semester_id=sem.id, section="A", batch_label="2024 Batch")
    eoff = CourseOffering(course_id=elective.id, semester_id=sem.id, section="A")
    db.add_all([off, eoff])
    db.flush()
    db.add(FacultyAssignment(offering_id=off.id, user_id=users["faculty"].id, role="instructor"))
    db.add(FacultyAssignment(offering_id=eoff.id, user_id=users["faculty"].id, role="instructor"))
    students = [Student(usn=f"1TS24MC{i:03d}", full_name=f"Student {i}", program_id=prog.id, batch_year=2024) for i in range(1, 7)]
    db.add_all(students)
    db.flush()
    for s in students:
        db.add(Enrolment(offering_id=off.id, student_id=s.id))
    db.add(Enrolment(offering_id=eoff.id, student_id=students[0].id, registration_type="elective"))
    cos = []
    for i, (thr, tgt) in enumerate([(50, 0.5), (50, 0.5), (50, 0.5), (35, 0.35)], 1):
        c = CourseOutcome(offering_id=off.id, code=f"CO{i}", description=f"Outcome {i}", order=i,
                          student_threshold=thr, target_fraction=tgt)
        db.add(c)
        cos.append(c)
    for i in range(1, 4):
        db.add(ProgramOutcome(program_id=prog.id, code=f"PO{i}", title=f"PO {i}", order=i))
    db.commit()
    return {"db": db, "users": users, "h": {k: auth(u) for k, u in users.items()}, "dept": dept, "prog": prog,
            "sem": sem, "year": y, "course": course, "offering": off, "elective_offering": eoff,
            "students": students, "cos": cos}
