"""Request/response schemas for users, organisation, courses, offerings and students."""
import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

Role = Literal["admin", "faculty", "coordinator"]
CourseType = Literal["theory", "theory_lab", "lab", "elective"]
Eligibility = Literal["eligible", "nsar", "nssr", "withdrawn"]
USN_RE = re.compile(r"^[A-Z0-9]{6,20}$")


def normalize_usn(v: str) -> str:
    return re.sub(r"\s+", "", str(v)).upper()


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- auth / users
class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserOut"


class UserOut(ORM):
    id: int
    email: str
    full_name: str
    role: str
    department_id: int | None
    is_active: bool
    last_login_at: datetime | None = None


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=8, max_length=128)
    role: Role
    department_id: int | None = None


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    full_name: str | None = Field(None, min_length=2, max_length=200)
    role: Role | None = None
    department_id: int | None = None
    is_active: bool | None = None
    password: str | None = Field(None, min_length=8, max_length=128)


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


# ---- organisation
class DepartmentIn(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=2, max_length=200)


class DepartmentOut(ORM, DepartmentIn):
    id: int


class ProgramIn(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=2, max_length=200)
    department_id: int


class ProgramOut(ORM, ProgramIn):
    id: int


class AcademicYearIn(BaseModel):
    label: str = Field(pattern=r"^\d{4}-\d{2,4}$", description="e.g. 2024-25")
    start_date: date | None = None
    end_date: date | None = None
    is_current: bool = False


class AcademicYearOut(ORM, AcademicYearIn):
    id: int


class SemesterIn(BaseModel):
    academic_year_id: int
    number: int = Field(ge=1, le=12)
    label: str = Field(min_length=1, max_length=50)


class SemesterOut(ORM, SemesterIn):
    id: int
    academic_year_label: str | None = None


# ---- courses / offerings
class CourseIn(BaseModel):
    code: str = Field(min_length=2, max_length=30)
    title: str = Field(min_length=2, max_length=200)
    course_type: CourseType
    credits: float | None = Field(None, ge=0, le=40)
    department_id: int
    program_id: int


class CourseOut(ORM, CourseIn):
    id: int


class OfferingIn(BaseModel):
    course_id: int
    semester_id: int
    section: str = Field("A", min_length=1, max_length=10)
    batch_label: str | None = None
    see_mode: Literal["co_wise", "question_wise"] = "co_wise"
    calculation_config_id: int | None = None
    notes: str | None = None


class OfferingUpdate(BaseModel):
    batch_label: str | None = None
    see_mode: Literal["co_wise", "question_wise"] | None = None
    calculation_config_id: int | None = None
    status: Literal["active", "closed"] | None = None
    notes: str | None = None


class AssignmentIn(BaseModel):
    user_id: int
    role: Literal["instructor", "reviewer"] = "instructor"


class AssignmentOut(ORM):
    id: int
    user_id: int
    role: str
    user_name: str
    user_email: str


class OfferingOut(BaseModel):
    id: int
    course_id: int
    course_code: str
    course_title: str
    course_type: str
    department_id: int
    department_code: str
    program_id: int
    semester_id: int
    semester_label: str
    semester_number: int
    academic_year_id: int
    academic_year: str
    section: str
    batch_label: str | None
    status: str
    see_mode: str
    calculation_config_id: int | None
    notes: str | None
    faculty: list[AssignmentOut]
    student_count: int
    co_count: int
    can_edit: bool = False


# ---- students
class StudentIn(BaseModel):
    usn: str
    full_name: str = Field(min_length=1, max_length=200)
    program_id: int
    batch_year: int | None = Field(None, ge=1990, le=2100)
    current_semester: int | None = Field(None, ge=1, le=12)
    section: str | None = Field(None, max_length=10)
    academic_year_id: int | None = None
    email: EmailStr | None = None

    @field_validator("usn")
    @classmethod
    def _usn(cls, v: str) -> str:
        v = normalize_usn(v)
        if not USN_RE.match(v):
            raise ValueError("USN must be 6-20 letters/digits")
        return v


class StudentUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=1, max_length=200)
    batch_year: int | None = None
    current_semester: int | None = Field(None, ge=1, le=12)
    section: str | None = None
    academic_year_id: int | None = None
    email: EmailStr | None = None
    is_active: bool | None = None


class StudentOut(ORM):
    id: int
    usn: str
    full_name: str
    program_id: int
    batch_year: int | None
    current_semester: int | None
    section: str | None
    academic_year_id: int | None
    email: str | None
    is_active: bool


class EnrolmentIn(BaseModel):
    student_ids: list[int] = Field(min_length=1)
    registration_type: Literal["regular", "elective"] = "regular"


class EnrolmentUpdate(BaseModel):
    eligibility: Eligibility | None = None
    registration_type: Literal["regular", "elective"] | None = None


class EnrolmentOut(BaseModel):
    id: int
    student_id: int
    usn: str
    full_name: str
    registration_type: str
    eligibility: str


TokenOut.model_rebuild()
