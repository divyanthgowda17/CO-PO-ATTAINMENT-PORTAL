"""Calculation parameters (the content of a CalculationConfig).

Every rule that the institution must decide is a parameter here. Nothing in the engine
assumes an institutional rule; the defaults below reproduce the *sample workbook*
(MCA262IA, 2024 batch) only, and are labelled as such wherever they are shown.
"""
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class ComponentWeights(BaseModel):
    """Contribution of each component, in percent. Must sum to 100."""
    cie: float = Field(60, ge=0, le=100)
    see: float = Field(30, ge=0, le=100)
    ces: float = Field(10, ge=0, le=100)

    @model_validator(mode="after")
    def _sum_100(self):
        total = round(self.cie + self.see + self.ces, 6)
        if total != 100:
            raise ValueError(f"Component weights must sum to 100 (got {total}).")
        return self

    def as_dict(self) -> dict[str, float]:
        return {"cie": self.cie, "see": self.see, "ces": self.ces}


class CieParams(BaseModel):
    # pooled_marks: sum of CO-mapped marks over all included assessments / sum of their maxima
    #   (this is what the sample workbook does: e.g. CO1 = (T1+T2+Q1+Q2 CO1 marks) / 58).
    # mean_of_assessment_percent: average of each assessment's CO percentage.
    aggregation: Literal["pooled_marks", "mean_of_assessment_percent"] = "pooled_marks"
    # A question mapped to several COs ("CO1, CO2" in the DevOps source files):
    # full_to_each counts the question fully toward each CO; split_equally divides marks and maxima.
    multi_co_policy: Literal["full_to_each", "split_equally"] = "full_to_each"
    # Absent ("AB") in an assessment. The sample workbook uses fixed CO maxima, which is
    # equivalent to count_as_zero; exclude_assessment drops that assessment for the student.
    absent_policy: Literal["count_as_zero", "exclude_assessment"] = "count_as_zero"
    # A blank mark for a present student. Default refuses to guess (student is incomplete).
    missing_mark_policy: Literal["incomplete", "count_as_zero"] = "incomplete"
    # Only submitted (finalised) assessments are used unless this is True.
    include_draft_assessments: bool = False
    # Marks above a declared CO maximum (possible with best-of tests whose papers weight the COs
    # differently, or a mis-entered mark) never count for more than 100% of the CO.
    cap_at_100: bool = True


class SeeParams(BaseModel):
    absent_policy: Literal["count_as_zero", "incomplete"] = "count_as_zero"


class CesParams(BaseModel):
    # Sample workbook: CES% = response / scale_max (e.g. response/3*10 for a 10% weight).
    normalization: Literal["divide_by_max", "min_max"] = "divide_by_max"
    # A student who did not respond to the survey (or to every item mapped to a CO):
    # renormalize: compute that student's CO score from the remaining components only;
    # count_as_zero: CES contributes 0; incomplete: student is reported as incomplete.
    non_respondent_policy: Literal["renormalize", "count_as_zero", "incomplete"] = "incomplete"


class AttainmentLevel(BaseModel):
    level: float
    min_percent: float = Field(ge=0, le=100)


class PoParams(BaseModel):
    # 'none' disables PO calculation. 'weighted_average' is the common articulation-weighted
    # average: PO = sum(level_ij * CO_value_i) / sum(level_ij). It is NOT an approved
    # institutional formula until method_approved is set by an administrator.
    method: Literal["none", "weighted_average"] = "weighted_average"
    co_value: Literal["attainment_percent", "attainment_level"] = "attainment_percent"
    allowed_levels: list[int] = Field(default_factory=lambda: [1, 2, 3])
    method_approved: bool = False


class CalculationParams(BaseModel):
    weights: ComponentWeights = Field(default_factory=ComponentWeights)
    # Optional per-course-type weights (theory, theory_lab, lab, elective).
    weights_by_course_type: dict[str, ComponentWeights] = Field(default_factory=dict)
    default_student_threshold: float = Field(50, ge=0, le=100)
    cie: CieParams = Field(default_factory=CieParams)
    see: SeeParams = Field(default_factory=SeeParams)
    ces: CesParams = Field(default_factory=CesParams)
    # When a CO has no data at all in a component for the whole course (sample: CO4 has no
    # CIE questions): no_renormalize keeps the remaining weights as-is (sample: CO4 max = 40,
    # threshold 35); renormalize rescales the remaining weights to 100.
    unavailable_component_policy: Literal["no_renormalize", "renormalize"] = "no_renormalize"
    # Which enrolments are excluded from the cohort entirely.
    excluded_eligibility: list[str] = Field(default_factory=lambda: ["nsar", "nssr", "withdrawn"])
    # eligible_enrolled: denominator = all eligible students; incomplete students count as not attained.
    # complete_only: denominator = eligible students with complete data.
    denominator_policy: Literal["eligible_enrolled", "complete_only"] = "eligible_enrolled"
    target_basis: Literal["baseline", "adjusted"] = "baseline"
    attainment_levels: list[AttainmentLevel] = Field(default_factory=list)
    rounding_decimals: int = Field(2, ge=0, le=6)
    po: PoParams = Field(default_factory=PoParams)

    def weights_for(self, course_type: str | None) -> ComponentWeights:
        if course_type and course_type in self.weights_by_course_type:
            return self.weights_by_course_type[course_type]
        return self.weights


SAMPLE_WORKBOOK_PARAMS = CalculationParams()  # defaults == sample workbook reproduction
