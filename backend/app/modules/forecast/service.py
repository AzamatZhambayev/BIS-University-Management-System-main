"""What-if tools for students. Read-only: nothing here writes marks.

All grading rules (scale, admission threshold, GPA) come from ``grades.service``, so a forecast
can never disagree with the real transcript.
"""

import math
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.transactions import transact
from app.core.exceptions import AppError
from app.models import Course, CourseSection, Registration, Semester
from app.modules.auth.schemas import UserOut
from app.modules.forecast.schemas import (
    Forecast,
    ForecastCourse,
    ForecastRequest,
    ScoreChange,
    SectionTargets,
    TargetOption,
)
from app.modules.grades.service import (
    ADMISSION_MIN,
    SCALE,
    SCORES,
    admitted,
    is_closed,
    letter,
    summarize,
    total,
)
from app.modules.students import repository as student_repo

FINAL_MAX = 40.0


def required_final(points_before_final: float, minimum_total: float) -> float | None:
    """Smallest final-exam mark (0.01 steps) that lifts the total to ``minimum_total``."""
    need = max(0.0, minimum_total - points_before_final)
    need = math.ceil(round(need * 100, 6)) / 100  # round() first removes float noise like .0000001
    return need if need <= FINAL_MAX else None


def target_options(a1: float | None, a2: float | None) -> tuple[float, bool, list[TargetOption]]:
    base = round((a1 or 0) + (a2 or 0), 2)
    can_sit = base >= ADMISSION_MIN
    options = []
    for low, name, points, traditional in SCALE[:-1]:  # F needs no plan
        need = required_final(base, low) if can_sit else None
        options.append(
            TargetOption(
                letter=name,
                grade_points=points,
                traditional=traditional,
                min_total=low,
                required_final_exam=need,
                reachable=need is not None,
            )
        )
    return base, can_sit, options


def with_changes(reg, change: ScoreChange | None) -> SimpleNamespace:
    values = {key: getattr(reg, key) for key in SCORES}
    if change is not None:
        for key in change.model_fields_set & set(SCORES):
            values[key] = getattr(change, key)
    return SimpleNamespace(**values)


async def enrolled_rows(db: AsyncSession, student_id: int):
    result = await db.execute(
        select(Registration, CourseSection, Course, Semester)
        .join(CourseSection, CourseSection.section_id == Registration.section_id)
        .join(Course, Course.course_id == CourseSection.course_id)
        .join(Semester, Semester.semester_id == Registration.semester_id)
        .where(Registration.student_id == student_id, Registration.status == "Enrolled")
        .order_by(Semester.start_date, Course.course_code)
    )
    return result.all()


async def forecast(actor: UserOut, payload: ForecastRequest) -> Forecast:
    async def operation(db: AsyncSession):
        student = await student_repo.student_for_user(db, actor.id)
        rows = await enrolled_rows(db, student.student_id)
        ids = [change.section_id for change in payload.courses]
        if len(set(ids)) != len(ids):
            raise AppError(422, "DUPLICATE_SECTION", "Each section may appear once.")
        if missing := set(ids) - {section.section_id for _, section, _, _ in rows}:
            raise AppError(404, "NOT_ENROLLED", f"Not enrolled in sections: {sorted(missing)}.")
        changes = {change.section_id: change for change in payload.courses}

        now, then, courses = [], [], []
        for reg, section, course, semester in rows:
            closed = is_closed(semester)
            change = changes.get(section.section_id)
            imagined = with_changes(reg, change)
            now.append((reg, course, closed))
            then.append((imagined, course, closed))
            grade = letter(imagined, closed)
            courses.append(
                ForecastCourse(
                    section_id=section.section_id,
                    course_code=course.course_code,
                    course_title=course.course_title,
                    credits=course.credits,
                    changed=change is not None,
                    current_total=total(reg),
                    current_letter=(g := letter(reg, closed)) and g[0],
                    projected_total=total(imagined),
                    projected_letter=grade and grade[0],
                    projected_grade_points=grade and grade[1],
                    projected_admitted=admitted(imagined),
                )
            )
        current, projected = summarize(now), summarize(then)
        change = (
            round(projected.gpa - current.gpa, 2)
            if projected.gpa is not None and current.gpa is not None
            else None
        )
        return Forecast(current=current, projected=projected, gpa_change=change, courses=courses)

    return await transact(operation)


async def section_targets(
    actor: UserOut, section_id: int, a1: float | None, a2: float | None
) -> SectionTargets:
    async def operation(db: AsyncSession):
        student = await student_repo.student_for_user(db, actor.id)
        rows = await enrolled_rows(db, student.student_id)
        row = next((r for r in rows if r[1].section_id == section_id), None)
        if row is None:
            raise AppError(404, "NOT_ENROLLED", "You are not enrolled in this section.")
        reg, _, course, _ = row
        first = reg.attestation_1 if a1 is None else a1
        second = reg.attestation_2 if a2 is None else a2
        if first is None or second is None:
            raise AppError(
                409,
                "ATTESTATIONS_MISSING",
                "Attestation marks are not entered yet; pass attestation_1 and attestation_2 "
                "to plan with expected values.",
            )
        base, can_sit, options = target_options(first, second)
        return SectionTargets(
            section_id=section_id,
            course_code=course.course_code,
            course_title=course.course_title,
            attestation_1=first,
            attestation_2=second,
            points_before_final=base,
            admitted=can_sit,
            hypothetical=a1 is not None or a2 is not None,
            options=options,
        )

    return await transact(operation)
