from app.models.academic import (  # noqa: F401
    AcademicYear, CoPoMapping, Course, CourseOffering, CourseOutcome, Department, Enrolment,
    FacultyAssignment, Program, ProgramOutcome, Semester, Student, User,
)
from app.models.assessment import (  # noqa: F401
    Assessment, AssessmentAttendance, AssessmentQuestion, CesItem, CesItemCoMapping, CesResponse,
    CesSurvey, QuestionCoMapping, SeeCoScore, StudentMark,
)
from app.models.system import (  # noqa: F401
    AuditLog, CalculationConfig, CalculationRun, GeneratedReport, ImportBatch,
)
