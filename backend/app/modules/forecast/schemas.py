from pydantic import Field

from app.common.schemas import Input, Output
from app.modules.grades.schemas import Summary


class ScoreChange(Input):
    """Hypothetical marks for one enrolled section.

    A field that is omitted keeps the real mark; an explicit null clears it ("what if I skip it").
    """

    section_id: int = Field(gt=0)
    attestation_1: float | None = Field(default=None, ge=0, le=30)
    attestation_2: float | None = Field(default=None, ge=0, le=30)
    final_exam: float | None = Field(default=None, ge=0, le=40)


class ForecastRequest(Input):
    courses: list[ScoreChange] = Field(min_length=1, max_length=30)


class ForecastCourse(Output):
    section_id: int
    course_code: str
    course_title: str
    credits: int
    changed: bool
    current_total: float
    current_letter: str | None
    projected_total: float
    projected_letter: str | None
    projected_grade_points: float | None
    projected_admitted: bool


class Forecast(Output):
    current: Summary
    projected: Summary
    gpa_change: float | None  # projected GPA minus current GPA; null while either is undefined
    courses: list[ForecastCourse]


class TargetOption(Output):
    letter: str
    grade_points: float
    traditional: str
    min_total: int  # points out of 100 the letter starts at
    required_final_exam: float | None  # null when unreachable (or not admitted to the exam)
    reachable: bool


class SectionTargets(Output):
    section_id: int
    course_code: str
    course_title: str
    attestation_1: float | None
    attestation_2: float | None
    points_before_final: float
    admitted: bool
    hypothetical: bool  # true when attestation marks came from the query string
    options: list[TargetOption]
