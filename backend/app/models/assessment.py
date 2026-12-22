"""CIE / SEE assessments, questions, CO mappings, marks; SEE CO-wise scores; CES surveys."""
from datetime import date, datetime

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, Float, ForeignKey, Integer, String, Text,
    UniqueConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.academic import CourseOutcome, Student, TimestampMixin

ASSESSMENT_TYPES = ("test", "quiz", "experiential", "assignment", "lab", "improvement", "see", "other")
ATTENDANCE = ("present", "absent", "exempt")


class Assessment(TimestampMixin, Base):
    __tablename__ = "assessments"
    __table_args__ = (
        UniqueConstraint("offering_id", "name"),
        CheckConstraint("component IN ('CIE','SEE')", name="component_valid"),
        CheckConstraint(f"assessment_type IN {ASSESSMENT_TYPES}", name="type_valid"),
        CheckConstraint("status IN ('draft','submitted')", name="status_valid"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    offering_id: Mapped[int] = mapped_column(ForeignKey("course_offerings.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    component: Mapped[str] = mapped_column(String(5), default="CIE")
    assessment_type: Mapped[str] = mapped_column(String(20), default="test")
    max_marks: Mapped[float] = mapped_column(Float)
    assessment_date: Mapped[date | None] = mapped_column(Date)
    include_in_attainment: Mapped[bool] = mapped_column(Boolean, default=True)
    order: Mapped[int] = mapped_column(Integer, default=0)
    # Marks are multiplied by this before they count ("50 reduced to 25" = 0.5).
    scale_factor: Mapped[float] = mapped_column(Float, default=1.0, server_default="1")
    # Assessments with the same group name compete; the best `best_of_count` count per student.
    best_of_group: Mapped[str | None] = mapped_column(String(50))
    best_of_count: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(10), default="draft")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    questions: Mapped[list["AssessmentQuestion"]] = relationship(
        back_populates="assessment", order_by="AssessmentQuestion.order", cascade="all, delete-orphan")


class AssessmentQuestion(TimestampMixin, Base):
    __tablename__ = "assessment_questions"
    __table_args__ = (
        UniqueConstraint("assessment_id", "label"),
        CheckConstraint("max_marks > 0", name="max_positive"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(20))
    max_marks: Mapped[float] = mapped_column(Float)
    order: Mapped[int] = mapped_column(Integer, default=0)
    assessment: Mapped[Assessment] = relationship(back_populates="questions")
    co_links: Mapped[list["QuestionCoMapping"]] = relationship(
        back_populates="question", cascade="all, delete-orphan")


class QuestionCoMapping(Base):
    __tablename__ = "question_co_mappings"
    __table_args__ = (UniqueConstraint("question_id", "co_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("assessment_questions.id", ondelete="CASCADE"), index=True)
    co_id: Mapped[int] = mapped_column(ForeignKey("course_outcomes.id", ondelete="CASCADE"), index=True)
    # Fraction of the question's marks that belongs to this CO. Null = the calculation rules decide.
    share: Mapped[float | None] = mapped_column(Float)
    question: Mapped[AssessmentQuestion] = relationship(back_populates="co_links")
    co: Mapped[CourseOutcome] = relationship()


class AssessmentAttendance(Base):
    """Absent / approved exemption for a student in one assessment (absence is not a zero)."""
    __tablename__ = "assessment_attendance"
    __table_args__ = (
        UniqueConstraint("assessment_id", "student_id"),
        CheckConstraint(f"status IN {ATTENDANCE}", name="attendance_valid"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(10), default="present")
    remark: Mapped[str | None] = mapped_column(String(255))


class StudentMark(Base):
    __tablename__ = "student_marks"
    __table_args__ = (
        UniqueConstraint("question_id", "student_id"),
        CheckConstraint("marks IS NULL OR marks >= 0", name="marks_non_negative"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("assessment_questions.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    marks: Mapped[float | None] = mapped_column(Float)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    updated_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class SeeCoScore(Base):
    """CO-wise SEE result for one student (percent 0..100). status='absent' keeps absence explicit."""
    __tablename__ = "see_co_scores"
    __table_args__ = (
        UniqueConstraint("offering_id", "student_id", "co_id"),
        CheckConstraint("percent IS NULL OR (percent >= 0 AND percent <= 100)", name="percent_range"),
        CheckConstraint("status IN ('present','absent','exempt')", name="see_status_valid"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    offering_id: Mapped[int] = mapped_column(ForeignKey("course_offerings.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    co_id: Mapped[int] = mapped_column(ForeignKey("course_outcomes.id", ondelete="CASCADE"), index=True)
    percent: Mapped[float | None] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(10), default="present")
    import_batch_id: Mapped[int | None] = mapped_column(ForeignKey("import_batches.id", ondelete="SET NULL"))
    student: Mapped[Student] = relationship()


class CesSurvey(TimestampMixin, Base):
    __tablename__ = "ces_surveys"
    __table_args__ = (CheckConstraint("scale_max > scale_min", name="scale_valid"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    offering_id: Mapped[int] = mapped_column(
        ForeignKey("course_offerings.id", ondelete="CASCADE"), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200), default="Course End Survey")
    scale_min: Mapped[float] = mapped_column(Float, default=1)
    scale_max: Mapped[float] = mapped_column(Float, default=3)
    scale_labels: Mapped[str | None] = mapped_column(Text)  # free text, e.g. "1=Low, 2=Medium, 3=High"
    items: Mapped[list["CesItem"]] = relationship(
        back_populates="survey", order_by="CesItem.number", cascade="all, delete-orphan")


class CesItem(Base):
    __tablename__ = "ces_items"
    __table_args__ = (UniqueConstraint("survey_id", "number"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    survey_id: Mapped[int] = mapped_column(ForeignKey("ces_surveys.id", ondelete="CASCADE"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    survey: Mapped[CesSurvey] = relationship(back_populates="items")
    co_links: Mapped[list["CesItemCoMapping"]] = relationship(back_populates="item", cascade="all, delete-orphan")


class CesItemCoMapping(Base):
    __tablename__ = "ces_item_co_mappings"
    __table_args__ = (UniqueConstraint("item_id", "co_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("ces_items.id", ondelete="CASCADE"), index=True)
    co_id: Mapped[int] = mapped_column(ForeignKey("course_outcomes.id", ondelete="CASCADE"), index=True)
    item: Mapped[CesItem] = relationship(back_populates="co_links")
    co: Mapped[CourseOutcome] = relationship()


class CesResponse(Base):
    __tablename__ = "ces_responses"
    __table_args__ = (UniqueConstraint("item_id", "student_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("ces_items.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    value: Mapped[float | None] = mapped_column(Float)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    import_batch_id: Mapped[int | None] = mapped_column(ForeignKey("import_batches.id", ondelete="SET NULL"))
    note: Mapped[str | None] = mapped_column(Text)
