"""Schemas for outcomes, assessments, marks, SEE, CES and calculation configs."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.engine.params import CalculationParams


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- outcomes
class CoIn(BaseModel):
    code: str = Field(pattern=r"^CO\d{1,2}$")
    description: str = Field(min_length=3)
    order: int = 0
    syllabus_weight: float | None = Field(None, ge=0, le=1)
    student_threshold: float | None = Field(None, ge=0, le=100)
    target_fraction: float | None = Field(None, ge=0, le=1)
    adjusted_target_fraction: float | None = Field(None, ge=0, le=1)
    cie_max_marks: float | None = Field(None, gt=0, le=1000)


class CoUpdate(BaseModel):
    description: str | None = Field(None, min_length=3)
    order: int | None = None
    syllabus_weight: float | None = Field(None, ge=0, le=1)
    student_threshold: float | None = Field(None, ge=0, le=100)
    target_fraction: float | None = Field(None, ge=0, le=1)
    adjusted_target_fraction: float | None = Field(None, ge=0, le=1)
    cie_max_marks: float | None = Field(None, gt=0, le=1000)


class CoOut(ORM, CoIn):
    id: int
    offering_id: int


class PoIn(BaseModel):
    code: str = Field(pattern=r"^(PO|PSO)\d{1,2}$")
    title: str = Field(min_length=2, max_length=200)
    description: str | None = None
    kind: Literal["PO", "PSO"] = "PO"
    order: int = 0


class PoOut(ORM, PoIn):
    id: int
    program_id: int


class MappingCell(BaseModel):
    co_id: int
    po_id: int
    level: int | None = Field(None, description="null removes the mapping")


class MatrixUpdate(BaseModel):
    cells: list[MappingCell]


# ---- assessments
AssessmentType = Literal["test", "quiz", "experiential", "assignment", "lab", "improvement", "see", "other"]


class QuestionIn(BaseModel):
    label: str = Field(min_length=1, max_length=20)
    max_marks: float = Field(gt=0, le=1000)
    co_ids: list[int] = Field(default_factory=list)
    # Optional fixed division of the marks, parallel to co_ids (fractions of the question).
    co_shares: list[float] | None = None

    @model_validator(mode="after")
    def _shares(self):
        if self.co_shares is not None:
            if len(self.co_shares) != len(self.co_ids):
                raise ValueError("Give one share per mapped CO")
            if any(s <= 0 or s > 1 for s in self.co_shares) or sum(self.co_shares) > 1.0001:
                raise ValueError("CO shares must be between 0 and 1 and add up to at most 1")
        return self


class AssessmentIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    component: Literal["CIE", "SEE"] = "CIE"
    assessment_type: AssessmentType = "test"
    max_marks: float = Field(gt=0, le=1000)
    assessment_date: date | None = None
    include_in_attainment: bool = True
    order: int = 0
    scale_factor: float = Field(1, gt=0, le=10)
    best_of_group: str | None = Field(None, max_length=50)
    best_of_count: int | None = Field(None, ge=1, le=20)


class AssessmentUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    assessment_type: AssessmentType | None = None
    max_marks: float | None = Field(None, gt=0, le=1000)
    assessment_date: date | None = None
    include_in_attainment: bool | None = None
    order: int | None = None
    scale_factor: float | None = Field(None, gt=0, le=10)
    best_of_group: str | None = Field(None, max_length=50)
    best_of_count: int | None = Field(None, ge=1, le=20)


class QuestionsReplace(BaseModel):
    questions: list[QuestionIn] = Field(min_length=1)

    @field_validator("questions")
    @classmethod
    def _unique(cls, v):
        labels = [q.label.strip().lower() for q in v]
        if len(labels) != len(set(labels)):
            raise ValueError("Question labels must be unique")
        return v


class QuestionOut(BaseModel):
    id: int
    label: str
    max_marks: float
    order: int
    co_ids: list[int]
    co_codes: list[str]
    co_shares: list[float] | None = None


class AssessmentOut(BaseModel):
    id: int
    offering_id: int
    name: str
    component: str
    assessment_type: str
    max_marks: float
    assessment_date: date | None
    include_in_attainment: bool
    order: int
    scale_factor: float
    best_of_group: str | None
    best_of_count: int | None
    status: str
    submitted_at: str | None
    questions: list[QuestionOut]
    question_total: float
    validation: list[str]
    progress: dict


class MarkEntry(BaseModel):
    student_id: int
    question_id: int
    marks: float | None


class AttendanceEntry(BaseModel):
    student_id: int
    status: Literal["present", "absent", "exempt"]
    remark: str | None = None


class MarksSave(BaseModel):
    marks: list[MarkEntry] = Field(default_factory=list)
    attendance: list[AttendanceEntry] = Field(default_factory=list)


# ---- SEE
class SeeCoEntryIn(BaseModel):
    student_id: int
    co_id: int
    percent: float | None = Field(None, ge=0, le=100)
    status: Literal["present", "absent", "exempt"] = "present"


class SeeCoSave(BaseModel):
    entries: list[SeeCoEntryIn]


# ---- CES
class CesItemIn(BaseModel):
    number: int = Field(ge=1)
    text: str = Field(min_length=1)
    co_ids: list[int] = Field(default_factory=list)


class CesSurveyIn(BaseModel):
    title: str = "Course End Survey"
    scale_min: float = 1
    scale_max: float = 3
    scale_labels: str | None = None
    items: list[CesItemIn] | None = None


# ---- calculation configs
class ConfigIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    params: CalculationParams
    notes: str | None = None
    status: Literal["draft"] = "draft"


class ConfigOut(BaseModel):
    id: int
    name: str
    version: int
    status: str
    is_default: bool
    params: dict
    notes: str | None
    created_at: str | None
    approved_at: str | None
    in_use: bool = False


class CalculateRequest(BaseModel):
    config_id: int | None = None
