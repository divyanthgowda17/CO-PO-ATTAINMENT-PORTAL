"""Users, organisation structure, courses, offerings, students and enrolments."""
from datetime import date, datetime

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey, Integer, String, Text,
    UniqueConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

ROLES = ("admin", "faculty", "coordinator")
COURSE_TYPES = ("theory", "theory_lab", "lab", "elective")
ELIGIBILITY = ("eligible", "nsar", "nssr", "withdrawn")


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Department(TimestampMixin, Base):
    __tablename__ = "departments"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    programs: Mapped[list["Program"]] = relationship(back_populates="department")


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(f"role IN {ROLES}", name="role_valid"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(200))
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id", ondelete="SET NULL"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    department: Mapped[Department | None] = relationship()


class Program(TimestampMixin, Base):
    __tablename__ = "programs"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id", ondelete="RESTRICT"), index=True)
    department: Mapped[Department] = relationship(back_populates="programs")
    outcomes: Mapped[list["ProgramOutcome"]] = relationship(
        back_populates="program", order_by="ProgramOutcome.order", cascade="all, delete-orphan")


class AcademicYear(TimestampMixin, Base):
    __tablename__ = "academic_years"
    id: Mapped[int] = mapped_column(primary_key=True)
    label: Mapped[str] = mapped_column(String(20), unique=True)  # e.g. "2024-25"
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False)
    semesters: Mapped[list["Semester"]] = relationship(back_populates="academic_year", order_by="Semester.number")


class Semester(TimestampMixin, Base):
    __tablename__ = "semesters"
    __table_args__ = (
        UniqueConstraint("academic_year_id", "number"),
        CheckConstraint("number BETWEEN 1 AND 12", name="number_range"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    academic_year_id: Mapped[int] = mapped_column(ForeignKey("academic_years.id", ondelete="CASCADE"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    label: Mapped[str] = mapped_column(String(50))  # e.g. "III Semester"
    academic_year: Mapped[AcademicYear] = relationship(back_populates="semesters")


class Course(TimestampMixin, Base):
    __tablename__ = "courses"
    __table_args__ = (
        # Paired courses (e.g. Data Science I and II) can carry the same code, so title is part of the key.
        UniqueConstraint("code", "title"),
        CheckConstraint(f"course_type IN {COURSE_TYPES}", name="course_type_valid"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), index=True)
    title: Mapped[str] = mapped_column(String(200))
    course_type: Mapped[str] = mapped_column(String(20))
    credits: Mapped[float | None] = mapped_column(Float)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id", ondelete="RESTRICT"), index=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="RESTRICT"), index=True)
    department: Mapped[Department] = relationship()
    program: Mapped[Program] = relationship()


class CourseOffering(TimestampMixin, Base):
    """One run of a course in a semester for one section (the unit of attainment)."""
    __tablename__ = "course_offerings"
    __table_args__ = (
        UniqueConstraint("course_id", "semester_id", "section"),
        CheckConstraint("see_mode IN ('co_wise','question_wise')", name="see_mode_valid"),
        CheckConstraint("status IN ('active','closed')", name="status_valid"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="RESTRICT"), index=True)
    semester_id: Mapped[int] = mapped_column(ForeignKey("semesters.id", ondelete="RESTRICT"), index=True)
    section: Mapped[str] = mapped_column(String(10), default="A")
    batch_label: Mapped[str | None] = mapped_column(String(50))  # e.g. "2024 Batch"
    status: Mapped[str] = mapped_column(String(10), default="active")
    see_mode: Mapped[str] = mapped_column(String(20), default="co_wise")
    calculation_config_id: Mapped[int | None] = mapped_column(
        ForeignKey("calculation_configs.id", ondelete="SET NULL"))
    # Course Details sheet: NSAR / NSSR counts are derived from enrolments; free-text notes allowed.
    notes: Mapped[str | None] = mapped_column(Text)

    course: Mapped[Course] = relationship()
    semester: Mapped[Semester] = relationship()
    assignments: Mapped[list["FacultyAssignment"]] = relationship(
        back_populates="offering", cascade="all, delete-orphan")
    outcomes: Mapped[list["CourseOutcome"]] = relationship(
        back_populates="offering", order_by="CourseOutcome.order", cascade="all, delete-orphan")
    enrolments: Mapped[list["Enrolment"]] = relationship(back_populates="offering", cascade="all, delete-orphan")


class FacultyAssignment(TimestampMixin, Base):
    __tablename__ = "faculty_assignments"
    __table_args__ = (
        UniqueConstraint("offering_id", "user_id"),
        CheckConstraint("role IN ('instructor','reviewer')", name="assignment_role_valid"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    offering_id: Mapped[int] = mapped_column(ForeignKey("course_offerings.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20), default="instructor")
    offering: Mapped[CourseOffering] = relationship(back_populates="assignments")
    user: Mapped[User] = relationship()


class Student(TimestampMixin, Base):
    __tablename__ = "students"
    id: Mapped[int] = mapped_column(primary_key=True)
    usn: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(200))
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="RESTRICT"), index=True)
    batch_year: Mapped[int | None] = mapped_column(Integer)
    current_semester: Mapped[int | None] = mapped_column(Integer)
    section: Mapped[str | None] = mapped_column(String(10))
    academic_year_id: Mapped[int | None] = mapped_column(ForeignKey("academic_years.id", ondelete="SET NULL"))
    email: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    program: Mapped[Program] = relationship()


class Enrolment(TimestampMixin, Base):
    """Student registration in an offering.

    registration_type='elective' records an elective registration: elective offerings
    accept only students explicitly registered for that elective. eligibility records
    NSAR/NSSR/withdrawn status, which the calculation denominator policy uses.
    """
    __tablename__ = "enrolments"
    __table_args__ = (
        UniqueConstraint("offering_id", "student_id"),
        CheckConstraint(f"eligibility IN {ELIGIBILITY}", name="eligibility_valid"),
        CheckConstraint("registration_type IN ('regular','elective')", name="registration_type_valid"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    offering_id: Mapped[int] = mapped_column(ForeignKey("course_offerings.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="RESTRICT"), index=True)
    registration_type: Mapped[str] = mapped_column(String(10), default="regular")
    eligibility: Mapped[str] = mapped_column(String(10), default="eligible")
    offering: Mapped[CourseOffering] = relationship(back_populates="enrolments")
    student: Mapped[Student] = relationship()


class CourseOutcome(TimestampMixin, Base):
    __tablename__ = "course_outcomes"
    __table_args__ = (UniqueConstraint("offering_id", "code"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    offering_id: Mapped[int] = mapped_column(ForeignKey("course_offerings.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(10))
    description: Mapped[str] = mapped_column(Text)
    order: Mapped[int] = mapped_column(Integer, default=0)
    # Course Articulation Matrix: "% in Syllabus" (fraction 0..1)
    syllabus_weight: Mapped[float | None] = mapped_column(Float)
    # Student-level CO score threshold (0..100). Null -> config default.
    student_threshold: Mapped[float | None] = mapped_column(Float)
    # Course Achievable Matrix: "% of Students to attain" (fraction 0..1)
    target_fraction: Mapped[float | None] = mapped_column(Float)
    # Adjusted achievable matrix (optional, needs approval per institution)
    adjusted_target_fraction: Mapped[float | None] = mapped_column(Float)
    # Declared CIE maximum for this CO. Null = add up the papers.
    cie_max_marks: Mapped[float | None] = mapped_column(Float)
    offering: Mapped[CourseOffering] = relationship(back_populates="outcomes")
    po_mappings: Mapped[list["CoPoMapping"]] = relationship(back_populates="co", cascade="all, delete-orphan")


class ProgramOutcome(TimestampMixin, Base):
    __tablename__ = "program_outcomes"
    __table_args__ = (
        UniqueConstraint("program_id", "code"),
        CheckConstraint("kind IN ('PO','PSO')", name="kind_valid"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(10))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(5), default="PO")
    order: Mapped[int] = mapped_column(Integer, default=0)
    program: Mapped[Program] = relationship(back_populates="outcomes")


class CoPoMapping(TimestampMixin, Base):
    __tablename__ = "co_po_mappings"
    __table_args__ = (UniqueConstraint("co_id", "po_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    co_id: Mapped[int] = mapped_column(ForeignKey("course_outcomes.id", ondelete="CASCADE"), index=True)
    po_id: Mapped[int] = mapped_column(ForeignKey("program_outcomes.id", ondelete="CASCADE"), index=True)
    level: Mapped[int] = mapped_column(Integer)  # validated against the config's allowed levels
    co: Mapped[CourseOutcome] = relationship(back_populates="po_mappings")
    po: Mapped[ProgramOutcome] = relationship()
