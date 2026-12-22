"""Loads the department's course workbooks into the portal database.

    python -m app.college.load <folder with the workbooks> [another folder ...] [--logins emails.csv]

Creates the MCA programme, academic years, courses, students, marks, SEE, CES and faculty
accounts, calculates every course and generates its report. Running it again skips courses
that already exist, so it never overwrites work done in the portal.

`emails.csv` (columns: name,email) sets the sign-in address of a faculty member. Without it
an address of the form name@copo.local is created, because the workbooks do not contain
faculty e-mail addresses. New passwords are random and printed once.
"""
from __future__ import annotations

import argparse
import csv
import re
import secrets
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.college.verify import METHOD_NAME, college_params
from app.college.workbooks import COS, CourseData, name_key, read_all
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import (
    AcademicYear, Assessment, AssessmentAttendance, AssessmentQuestion, CalculationConfig, CesItem, CesItemCoMapping,
    CesResponse, CesSurvey, Course, CourseOffering, CourseOutcome, Department, Enrolment, FacultyAssignment, Program,
    ProgramOutcome, QuestionCoMapping, SeeCoScore, Semester, Student, StudentMark, User,
)
from app.services.attainment_service import run_calculation
from app.services.audit import audit
from app.services.reports.report_service import generate_report

ROMAN = {1: "I", 2: "II", 3: "III", 4: "IV"}
# NBA programme outcomes for MCA. The CO-PO levels themselves are entered by the course faculty.
PROGRAMME_OUTCOMES = [
    "Computational knowledge", "Problem analysis", "Design and development of solutions",
    "Investigation of complex computing problems", "Modern tool usage", "Professional ethics", "Life-long learning",
    "Project management and finance", "Communication efficacy", "Societal and environmental concern",
    "Individual and team work", "Innovation and entrepreneurship",
]


def person_key(name: str) -> str:
    return name_key(re.sub(r"^(Dr|Prof|Mr|Mrs|Ms)\.\s*", "", name))


class Loader:
    def __init__(self, db: Session, emails: dict[str, str]):
        self.db, self.emails, self.new_logins = db, emails, []

    def one(self, model, defaults=None, **key):
        row = self.db.scalar(select(model).filter_by(**key))
        if row is None:
            row = model(**key, **(defaults or {}))
            self.db.add(row)
            self.db.flush()
        return row

    def account(self, full_name: str, role: str, dept: Department) -> User:
        for u in self.db.scalars(select(User).where(User.role == role)):
            if person_key(u.full_name) == person_key(full_name):
                return u
        login = self.emails.get(person_key(full_name))
        if not login:
            words = re.findall(r"[A-Za-z]+", re.sub(r"^(Dr|Prof|Mr|Mrs|Ms)\.\s*", "", full_name))
            login = ".".join(sorted(words, key=lambda w: len(w) == 1)).lower() + "@copo.local"
        password = secrets.token_urlsafe(9)
        u = User(email=login.lower(), full_name=full_name, role=role, department_id=dept.id, hashed_password=hash_password(password))
        self.db.add(u)
        self.db.flush()
        self.new_logins.append((role, full_name, u.email, password))
        return u

    def foundation(self):
        self.dept = self.one(Department, {"name": "Department of MCA"}, code="MCA")
        self.prog = self.one(Program, {"name": "Master of Computer Applications", "department_id": self.dept.id}, code="MCA")
        for i, t in enumerate(PROGRAMME_OUTCOMES, 1):
            self.one(ProgramOutcome, {"title": t, "order": i}, program_id=self.prog.id, code=f"PO{i}")
        self.admin = self.account("Portal Administrator", "admin", self.dept)
        self.config = self.db.scalar(select(CalculationConfig).where(CalculationConfig.name == METHOD_NAME))
        if self.config is None:
            self.config = CalculationConfig(
                name=METHOD_NAME, version=1, status="approved", is_default=True, approved_at=datetime.now(timezone.utc),
                params=college_params().model_dump(mode="json"), created_by_id=self.admin.id,
                notes="Weights, blank-mark and survey rules follow the CO attainment workbooks published by the department "
                      "(2022, 2023 and 2024 batches). PO attainment is the articulation-weighted average of CO attainment; "
                      "the workbooks contain no PO calculation.")
            self.db.add(self.config)
            self.db.flush()

    def students(self, c: CourseData) -> dict[str, Student]:
        out = {}
        for usn, name in c.students:
            s = self.db.scalar(select(Student).where(Student.usn == usn))
            if s is None:
                s = Student(usn=usn, full_name=name, program_id=self.prog.id, batch_year=2000 + int(usn[3:5]))
                self.db.add(s)
            s.email = s.email or c.emails.get(usn)
            out[usn] = s
        self.db.flush()
        return out

    def course(self, c: CourseData) -> CourseOffering | None:
        db = self.db
        course = self.one(Course, {"course_type": c.course_type, "department_id": self.dept.id, "program_id": self.prog.id},
                          code=c.code, title=c.title)
        y = int(c.academic_year[:4])
        year = self.one(AcademicYear, {"start_date": date(y, 8, 1), "end_date": date(y + 1, 7, 31)}, label=c.academic_year)
        sem = self.one(Semester, {"label": f"{ROMAN[c.semester]} Semester"}, academic_year_id=year.id, number=c.semester)
        if db.scalar(select(CourseOffering).filter_by(course_id=course.id, semester_id=sem.id, section="ALL")):
            return None
        off = CourseOffering(course_id=course.id, semester_id=sem.id, section="ALL", batch_label=f"{c.batch} Batch",
                             calculation_config_id=self.config.id, notes=f"Loaded from the department workbook {c.source}")
        db.add(off)
        db.flush()
        for f in c.faculty:
            db.add(FacultyAssignment(offering_id=off.id, user_id=self.account(f, "faculty", self.dept).id, role="instructor"))
        st = self.students(c)
        db.add_all(Enrolment(offering_id=off.id, student_id=s.id, eligibility=c.eligibility.get(u, "eligible")) for u, s in st.items())
        co = {}
        for i, x in enumerate(c.cos):
            co[x["code"]] = CourseOutcome(
                offering_id=off.id, code=x["code"], description=x["description"], order=i, syllabus_weight=x["syllabus"],
                student_threshold=x["threshold"], target_fraction=x["target"], adjusted_target_fraction=x.get("adjusted"),
                cie_max_marks=x["cie_max"])
        db.add_all(co.values())
        db.flush()
        for i, p in enumerate(c.papers):
            a = Assessment(offering_id=off.id, name=p.name, component="CIE", assessment_type=p.kind, max_marks=p.max_marks, order=i,
                           include_in_attainment=p.counted, scale_factor=p.scale, best_of_group=p.group, best_of_count=p.best_of,
                           status="submitted", submitted_at=datetime.now(timezone.utc))
            db.add(a)
            db.flush()
            for k, it in enumerate(p.items):
                q = AssessmentQuestion(assessment_id=a.id, label=it.label, max_marks=it.max_marks, order=k)
                db.add(q)
                db.flush()
                split = len(it.shares) > 1
                db.add_all(QuestionCoMapping(question_id=q.id, co_id=co[x].id, share=v if split else None) for x, v in it.shares.items())
                db.add_all(StudentMark(question_id=q.id, student_id=st[u].id, marks=m[it.label])
                           for u, m in p.marks.items() if u in st and it.label in m)
            db.add_all(AssessmentAttendance(assessment_id=a.id, student_id=s.id, status="absent")
                       for u, s in st.items() if u not in p.marks)
        for u, s in st.items():
            v = c.see.get(u, {})
            db.add_all(SeeCoScore(offering_id=off.id, student_id=s.id, co_id=co[x].id, percent=v.get(x),
                                  status="present" if x in v else "absent") for x in COS)
        survey = CesSurvey(offering_id=off.id, scale_min=1, scale_max=3, scale_labels="1 = Low, 2 = Medium, 3 = High")
        db.add(survey)
        db.flush()
        for i, (code, question) in enumerate(zip(COS, c.ces_items), 1):
            item = CesItem(survey_id=survey.id, number=i, text=question or f"Attainment of {code}")
            db.add(item)
            db.flush()
            db.add(CesItemCoMapping(item_id=item.id, co_id=co[code].id))
            db.add_all(CesResponse(item_id=item.id, student_id=st[u].id, value=v[code], responded_at=v["at"])
                       for u, v in c.ces.items() if u in st and code in v)
        audit(db, self.admin, "import.workbook", "offering", off.id, offering_id=off.id, source=c.source)
        db.commit()
        db.refresh(off)
        run = run_calculation(db, off, self.admin, self.config)
        audit(db, self.admin, "calculation.executed", "calculation_run", run.id, offering_id=off.id, config=run.config_label)
        rep = generate_report(db, run, self.admin)
        audit(db, self.admin, "report.generated", "report", rep.id, offering_id=off.id, filename=rep.filename)
        db.commit()
        print(f"{c.code} {c.title} {c.batch}: " + ", ".join(f"{x['code']} {x['attainment_percent']}%" for x in run.results["cos"]))
        return off


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path, nargs="+")
    ap.add_argument("--logins", type=Path)
    a = ap.parse_args()
    emails = {}
    if a.logins:
        with a.logins.open(newline="") as f:
            emails = {person_key(r["name"]): r["email"].strip() for r in csv.DictReader(f)}
    courses = [c for f in a.folder for c in read_all(f)]
    if not courses:
        raise SystemExit(f"No known course workbook in {[str(f) for f in a.folder]}")
    db = SessionLocal()
    ld = Loader(db, emails)
    ld.foundation()
    for c in sorted(courses, key=lambda c: (c.academic_year, c.semester)):
        if ld.course(c) is None:
            print(f"{c.code} {c.title} {c.batch}: already in the portal, skipped")
    years = db.scalars(select(AcademicYear).order_by(AcademicYear.label)).all()
    if years and not any(y.is_current for y in years):
        years[-1].is_current = True
    db.commit()
    if ld.new_logins:
        print("\nNew accounts (passwords are shown only here):")
        for role, name, email, pw in ld.new_logins:
            print(f"  {role:8s} {name:28s} {email:36s} {pw}")


if __name__ == "__main__":
    main()
