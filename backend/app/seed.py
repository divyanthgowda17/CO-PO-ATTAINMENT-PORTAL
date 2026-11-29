"""Seed the database with SYNTHETIC demonstration data.

    python -m app.seed            # seed an empty database
    python -m app.seed --reset    # drop all data first (development only!)

All people, USNs and marks below are generated. Nothing here is real student data
and nothing here is an institutional rule: the calculation config is labelled as a
demonstration reproduction of the sample workbook's method.
"""
import argparse
import random
import sys
from datetime import date

from sqlalchemy import select

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models import (
    AcademicYear, Assessment, AssessmentAttendance, AssessmentQuestion, CalculationConfig, CesItem, CesItemCoMapping,
    CesResponse, CesSurvey, CoPoMapping, Course, CourseOffering, CourseOutcome, Department, Enrolment, FacultyAssignment,
    Program, ProgramOutcome, QuestionCoMapping, SeeCoScore, Semester, Student, StudentMark, User,
)
from app.services.attainment_service import run_calculation
from app.services.audit import audit
from app.services.engine.params import CalculationParams
from app.services.reports.report_service import generate_report

DEMO_PASSWORD = "Demo@12345"
FIRST = ["Aarav", "Diya", "Ishaan", "Meera", "Kabir", "Ananya", "Rohan", "Saanvi", "Vihaan", "Tara", "Arjun", "Nisha",
         "Dev", "Kavya", "Neel", "Riya", "Aditya", "Pooja", "Karthik", "Sneha", "Varun", "Lakshmi", "Manav", "Shreya"]
LAST = ["Rao", "Iyer", "Shetty", "Kulkarni", "Nair", "Gowda", "Hegde", "Menon", "Patil", "Reddy", "Joshi", "Bhat"]

# Generic, clearly-labelled placeholders. Replace with the program's approved PO statements.
PO_TITLES = ["Foundation knowledge", "Problem analysis", "Design and development of solutions", "Modern tool usage",
             "Individual and team work", "Communication", "Lifelong learning", "Professional ethics"]


def add_paper(db, off, name, atype, questions, cos, status="submitted", order=0, component="CIE", d=None):
    """questions: list of (label, max, [co index...])"""
    a = Assessment(offering_id=off.id, name=name, component=component, assessment_type=atype,
                   max_marks=sum(q[1] for q in questions), status=status, order=order, assessment_date=d)
    db.add(a)
    db.flush()
    for i, (label, mx, co_idx) in enumerate(questions):
        q = AssessmentQuestion(assessment_id=a.id, label=label, max_marks=mx, order=i)
        db.add(q)
        db.flush()
        for ci in co_idx:
            db.add(QuestionCoMapping(question_id=q.id, co_id=cos[ci].id))
    db.flush()
    db.refresh(a)
    return a


def fill_marks(db, rng, a, students, ability, absent=(), exempt=(), blank_for=()):
    for s in students:
        if s.id in absent or s.id in exempt:
            db.add(AssessmentAttendance(assessment_id=a.id, student_id=s.id, status="absent" if s.id in absent else "exempt",
                                        remark="Medical leave (demo)" if s.id in exempt else None))
            continue
        for q in a.questions:
            if s.id in blank_for and q.order == 0:
                continue  # deliberately missing mark to demonstrate validation
            p = min(1.0, max(0.0, rng.gauss(ability[s.id], 0.18)))
            step = 0.5 if q.max_marks <= 1 else 1
            m = round(p * q.max_marks / step) * step
            db.add(StudentMark(question_id=q.id, student_id=s.id, marks=min(m, q.max_marks)))


def seed(reset: bool = False):
    if reset:
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
    db = SessionLocal()
    if db.scalar(select(User.id).limit(1)):
        print("Database already has data; use --reset to recreate it (development only).")
        return
    rng = random.Random(2024)

    dept = Department(code="MCA", name="Department of MCA")
    db.add(dept)
    db.flush()
    prog = Program(code="MCA", name="Master of Computer Applications", department_id=dept.id)
    db.add(prog)
    db.flush()

    pw = hash_password(DEMO_PASSWORD)
    admin = User(email="admin@demo.local", full_name="Demo Administrator", hashed_password=pw, role="admin")
    fac_a = User(email="faculty1@demo.local", full_name="Dr. Demo Faculty One", hashed_password=pw, role="faculty", department_id=dept.id)
    fac_b = User(email="faculty2@demo.local", full_name="Prof. Demo Faculty Two", hashed_password=pw, role="faculty", department_id=dept.id)
    coord = User(email="coordinator@demo.local", full_name="Demo Department Coordinator", hashed_password=pw,
                 role="coordinator", department_id=dept.id)
    db.add_all([admin, fac_a, fac_b, coord])
    db.flush()

    for i, t in enumerate(PO_TITLES, 1):
        db.add(ProgramOutcome(program_id=prog.id, code=f"PO{i}", title=f"{t} (demo placeholder)", order=i,
                              description="Placeholder text. Replace with the program's approved PO statement."))
    db.add(ProgramOutcome(program_id=prog.id, code="PSO1", kind="PSO", order=1, title="Program-specific outcome 1 (demo placeholder)"))
    db.flush()
    pos = db.scalars(select(ProgramOutcome).where(ProgramOutcome.program_id == prog.id).order_by(ProgramOutcome.kind, ProgramOutcome.order)).all()

    cfg = CalculationConfig(
        name="Sample workbook method (demo)", version=1, status="demo", is_default=True,
        params=CalculationParams().model_dump(mode="json"), created_by_id=admin.id,
        notes="Reproduces the method observed in the sample workbook MCA262IA_DevOps_Batch_2024.xlsx: "
              "CIE 60 / SEE 30 / CES 10, student threshold 50 (per-CO override), pooled CIE marks, CES = response / scale max. "
              "NOT an approved institutional rule; confirm with faculty before official use.")
    db.add(cfg)
    db.flush()

    y_prev = AcademicYear(label="2023-24", start_date=date(2023, 8, 1), end_date=date(2024, 7, 31))
    y_cur = AcademicYear(label="2024-25", start_date=date(2024, 8, 1), end_date=date(2025, 7, 31), is_current=True)
    db.add_all([y_prev, y_cur])
    db.flush()
    s_prev = Semester(academic_year_id=y_prev.id, number=3, label="III Semester")
    s_cur3 = Semester(academic_year_id=y_cur.id, number=3, label="III Semester")
    s_cur1 = Semester(academic_year_id=y_cur.id, number=1, label="I Semester")
    db.add_all([s_prev, s_cur3, s_cur1])
    db.flush()

    def students_for(batch, n, prefix):
        out = []
        for i in range(1, n + 1):
            name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
            s = Student(usn=f"{prefix}{i:03d}", full_name=name, program_id=prog.id, batch_year=batch, current_semester=3,
                        section="A", academic_year_id=y_cur.id if batch == 2024 else y_prev.id,
                        email=f"{prefix.lower()}{i:03d}@students.demo.local")
            db.add(s)
            out.append(s)
        db.flush()
        return out

    batch24 = students_for(2024, 36, "1DM24MC")
    batch23 = students_for(2023, 30, "1DM23MC")

    devops = Course(code="DEMO261", title="DevOps Automation (demo)", course_type="theory_lab", credits=4,
                    department_id=dept.id, program_id=prog.id)
    iot = Course(code="DEMO262", title="Internet of Things (demo)", course_type="theory", credits=3,
                 department_id=dept.id, program_id=prog.id)
    cloud = Course(code="DEMO2E1", title="Cloud Computing - Elective (demo)", course_type="elective", credits=3,
                   department_id=dept.id, program_id=prog.id)
    db.add_all([devops, iot, cloud])
    db.flush()

    def make_offering(course, sem, batch_label, faculty, studs, reg="regular"):
        off = CourseOffering(course_id=course.id, semester_id=sem.id, section="A", batch_label=batch_label,
                             calculation_config_id=None)
        db.add(off)
        db.flush()
        db.add(FacultyAssignment(offering_id=off.id, user_id=faculty.id, role="instructor"))
        for s in studs:
            db.add(Enrolment(offering_id=off.id, student_id=s.id, registration_type=reg))
        db.flush()
        return off

    def make_cos(off, specs):
        cos = []
        for i, (code, desc, syl, thr, tgt, adj) in enumerate(specs):
            c = CourseOutcome(offering_id=off.id, code=code, description=desc, order=i, syllabus_weight=syl,
                              student_threshold=thr, target_fraction=tgt, adjusted_target_fraction=adj)
            db.add(c)
            cos.append(c)
        db.flush()
        return cos

    devops_cos_spec = [
        ("CO1", "Understand container fundamentals, installation and working with containers", 0.33, 50, 0.50, 0.85),
        ("CO2", "Use containers to move applications across environments with continuous integration and delivery", 0.34, 50, 0.50, 0.85),
        ("CO3", "Perform automated image builds and run container images on an orchestrator", 0.23, 50, 0.50, 0.85),
        ("CO4", "Explore orchestrator architecture to set up and manage cluster lifecycles", 0.10, 35, 0.35, 0.75),
    ]
    test_paper = [("1a", 5, [0]), ("1b", 5, [0]), ("2a", 5, [0]), ("2b", 5, [1]), ("3a", 5, [0]), ("3b", 5, [0]),
                  ("4", 10, [1]), ("5", 10, [3])]
    quiz_paper = [(str(i), 1, [0 if i in (1, 2, 4, 6) else 1]) for i in range(1, 11)]

    def full_offering(course, sem, batch_label, faculty, studs, cos_spec, see_missing=1, quiz2_status="submitted", seed_shift=0.0):
        off = make_offering(course, sem, batch_label, faculty, studs)
        cos = make_cos(off, cos_spec)
        ability = {s.id: min(0.95, max(0.25, rng.gauss(0.66 + seed_shift, 0.14))) for s in studs}
        t1 = add_paper(db, off, "Test 1", "test", test_paper, cos, order=1, d=date(2024, 9, 20))
        t2 = add_paper(db, off, "Test 2", "test", [(l, m, [2] if l in ("2b", "4") else c) for l, m, c in test_paper], cos, order=2,
                       d=date(2024, 10, 25))
        q1 = add_paper(db, off, "Quiz 1", "quiz", quiz_paper, cos, order=3, d=date(2024, 9, 10))
        q2 = add_paper(db, off, "Quiz 2", "quiz", quiz_paper, cos, order=4, status=quiz2_status, d=date(2024, 10, 15))
        fill_marks(db, rng, t1, studs, ability, absent={studs[4].id})
        fill_marks(db, rng, t2, studs, ability, exempt={studs[7].id})
        fill_marks(db, rng, q1, studs, ability)
        fill_marks(db, rng, q2, studs, ability, blank_for={studs[2].id} if quiz2_status == "draft" else set())
        for i, s in enumerate(studs):
            if i >= len(studs) - see_missing:
                continue  # SEE not uploaded for this student -> reported as incomplete
            for c in cos:
                if i == 10:
                    db.add(SeeCoScore(offering_id=off.id, student_id=s.id, co_id=c.id, percent=None, status="absent"))
                else:
                    pct = round(min(1, max(0, rng.gauss(ability[s.id] + 0.1, 0.1))) * 100, 0)
                    db.add(SeeCoScore(offering_id=off.id, student_id=s.id, co_id=c.id, percent=pct))
        survey = CesSurvey(offering_id=off.id, scale_min=1, scale_max=3, scale_labels="1 = Low, 2 = Medium, 3 = High")
        db.add(survey)
        db.flush()
        for i, c in enumerate(cos, 1):
            item = CesItem(survey_id=survey.id, number=i, text=f"{i}. To what extent did the course help you achieve: {c.description}?")
            db.add(item)
            db.flush()
            db.add(CesItemCoMapping(item_id=item.id, co_id=c.id))
            for j, s in enumerate(studs):
                if j % 9 == 5:
                    continue  # non-respondent
                db.add(CesResponse(item_id=item.id, student_id=s.id, value=float(min(3, max(1, round(rng.gauss(2.5, 0.6)))))))
        levels = [[3, 2, 0, 2, 0, 0, 1, 0, 2], [2, 3, 2, 3, 0, 0, 0, 0, 2], [1, 2, 3, 3, 0, 0, 0, 0, 3], [1, 2, 2, 2, 2, 0, 1, 0, 2]]
        for ci, c in enumerate(cos):
            for pj, po in enumerate(pos):
                if levels[ci % 4][pj]:
                    db.add(CoPoMapping(co_id=c.id, po_id=po.id, level=levels[ci % 4][pj]))
        db.flush()
        db.refresh(off)
        return off

    off_prev = full_offering(devops, s_prev, "2023 Batch", fac_a, batch23, devops_cos_spec, seed_shift=-0.05)
    off_dev = full_offering(devops, s_cur3, "2024 Batch", fac_a, batch24, devops_cos_spec)
    iot_spec = [
        ("CO1", "Explain sensing, actuation and IoT system architecture", 0.25, None, 0.6, None),
        ("CO2", "Program microcontroller platforms to acquire and process sensor data", 0.30, None, 0.6, None),
        ("CO3", "Apply IoT communication protocols for device-to-cloud messaging", 0.25, None, 0.55, None),
        ("CO4", "Design an IoT solution for a domain problem", 0.20, None, 0.5, None),
    ]
    off_iot = full_offering(iot, s_cur3, "2024 Batch", fac_b, batch24, iot_spec, see_missing=0, quiz2_status="draft", seed_shift=0.03)

    # Elective: only registered students; partial data (no SEE yet) to show incomplete-data monitoring.
    elective_students = batch24[::3]
    off_cloud = make_offering(cloud, s_cur3, "2024 Batch", fac_b, elective_students, reg="elective")
    ccos = make_cos(off_cloud, [
        ("CO1", "Describe cloud service and deployment models", 0.4, None, 0.6, None),
        ("CO2", "Deploy and scale applications on a cloud platform", 0.35, None, 0.6, None),
        ("CO3", "Evaluate cloud security and cost trade-offs", 0.25, None, 0.5, None),
    ])
    ab = {s.id: min(0.95, max(0.3, rng.gauss(0.7, 0.12))) for s in elective_students}
    ct1 = add_paper(db, off_cloud, "Test 1", "test", [("1", 10, [0]), ("2", 10, [0, 1]), ("3", 15, [1]), ("4", 15, [2])], ccos, order=1)
    fill_marks(db, rng, ct1, elective_students, ab)
    add_paper(db, off_cloud, "Assignment 1", "assignment", [("1", 10, [1]), ("2", 10, [2])], ccos, status="draft", order=2)

    # Previous-year offering of DEMO262 left empty to show a course awaiting setup.
    make_offering(iot, s_cur1, "2024 Batch", fac_b, [])

    audit(db, admin, "seed.loaded", details_note="Synthetic demonstration data loaded")
    db.commit()

    for off in (off_prev, off_dev, off_iot):
        db.refresh(off)
        run = run_calculation(db, off, fac_a if off.id != off_iot.id else fac_b, cfg)
        audit(db, admin, "calculation.executed", "calculation_run", run.id, offering_id=off.id, config=run.config_label, seed=True)
        if off.id == off_dev.id:
            rep = generate_report(db, run, fac_a)
            audit(db, fac_a, "report.generated", "report", rep.id, offering_id=off.id, filename=rep.filename, seed=True)
    db.commit()
    print("Seeded synthetic demo data.")
    print(f"  Logins (password for all: {DEMO_PASSWORD}):")
    for u in (admin, fac_a, fac_b, coord):
        print(f"   {u.role:12s} {u.email}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reset", action="store_true", help="drop and recreate all tables first (destroys data)")
    args = ap.parse_args()
    from app.core.config import get_settings
    if args.reset and get_settings().environment == "production":
        sys.exit("Refusing to reset a production database.")
    seed(reset=args.reset)
