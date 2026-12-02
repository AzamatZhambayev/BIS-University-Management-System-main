import hashlib
import hmac
import secrets
from datetime import date, datetime, timedelta

from sqlalchemy import and_, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.common import repository as repo
from app.common.transactions import transact
from app.core.exceptions import AppError
from app.models import (
    Course,
    CourseSection,
    LoginFailure,
    Registration,
    Room,
    SectionMeeting,
    Semester,
    Student,
)
from app.modules.attendance.models import Attendance, CheckInSession
from app.modules.attendance.schemas import (
    AttendanceInput,
    AttendanceRecord,
    AttendanceRow,
    AttendanceSheet,
    CheckInCode,
    CheckInResult,
    ClassOut,
    CourseAttendance,
    SemesterAttendance,
    StudentAttendance,
)
from app.modules.auth import repository as auth_repo
from app.modules.auth.schemas import UserOut
from app.modules.students import repository as student_repo

CODE_PERIOD = 30  # seconds each check-in code is shown
LATE_AFTER = timedelta(minutes=15)  # self check-in after start + this counts as LATE
CHECK_IN_FAILURE_WINDOW = timedelta(minutes=15)
# 10 guesses against ~2 valid codes in a million: brute force is hopeless, typos still fit.
MAX_CHECK_IN_FAILURES = 10


def _now() -> datetime:
    # ponytail: server-local clock, same as grades; add a campus timezone setting if servers move.
    return datetime.now().astimezone()


def _today() -> date:
    return _now().date()


def check_in_code(secret: str, moment: datetime) -> str:
    """TOTP-style: the same secret and 30-second step always give the same 6 digits."""
    step = str(int(moment.timestamp()) // CODE_PERIOD).encode()
    digest = hmac.new(secret.encode(), step, hashlib.sha256).digest()
    return f"{int.from_bytes(digest[:4]) % 1_000_000:06d}"


def _code_matches(secret: str, code: str, now: datetime) -> bool:
    # The previous code stays valid too, so a slow connection at the rotation isn't refused.
    return any(
        hmac.compare_digest(check_in_code(secret, moment), code)
        for moment in (now, now - timedelta(seconds=CODE_PERIOD))
    )


def _class_query(day: date):
    enrolled = (
        select(func.count())
        .where(
            Registration.section_id == CourseSection.section_id,
            Registration.status == "Enrolled",
        )
        .scalar_subquery()
    )
    marked = (
        select(func.count())
        .select_from(Attendance)
        .join(Registration, Registration.registration_id == Attendance.registration_id)
        .where(
            Registration.section_id == CourseSection.section_id,
            Registration.status == "Enrolled",
            Attendance.class_date == day,
            Attendance.start_time == SectionMeeting.start_time,
        )
        .scalar_subquery()
    )
    return (
        select(SectionMeeting, CourseSection, Course, Room.code, enrolled, marked)
        .join(CourseSection, CourseSection.section_id == SectionMeeting.section_id)
        .join(Course, Course.course_id == CourseSection.course_id)
        .join(Semester, Semester.semester_id == CourseSection.semester_id)
        .outerjoin(Room, Room.room_id == SectionMeeting.room_id)
        .where(
            SectionMeeting.meeting_day == day.weekday(),
            Semester.start_date <= day,
            Semester.end_date >= day,
        )
        .order_by(SectionMeeting.start_time, Course.course_code)
    )


def _class_out(day: date, meeting, section, course, room_code, enrolled, marked) -> ClassOut:
    return ClassOut(
        meeting_id=meeting.id,
        section_id=section.section_id,
        course_code=course.course_code,
        course_title=course.course_title,
        section_number=section.section_number,
        class_date=day,
        start_time=meeting.start_time,
        end_time=meeting.end_time,
        room_code=room_code,
        enrolled=enrolled,
        marked=marked,
    )


async def classes_on(actor: UserOut, day: date) -> list[ClassOut]:
    async def operation(db: AsyncSession):
        rows = await db.execute(_class_query(day).where(CourseSection.teacher_id == actor.id))
        return [_class_out(day, *row) for row in rows.all()]

    return await transact(operation)


async def _lesson(db: AsyncSession, actor: UserOut, meeting_id: int, day: date) -> ClassOut:
    await repo.require(db, SectionMeeting, meeting_id)
    row = (await db.execute(_class_query(day).where(SectionMeeting.id == meeting_id))).one_or_none()
    if row is None:
        # Wrong weekday or outside the semester: this meeting has no class on that date.
        raise AppError(404, "NO_CLASS", "This class does not take place on that date.")
    if row[1].teacher_id != actor.id:
        raise AppError(403, "FORBIDDEN", "Section is assigned to another teacher.")
    return _class_out(day, *row)


async def _sheet(db: AsyncSession, lesson: ClassOut) -> AttendanceSheet:
    rows = await db.execute(
        select(Registration.registration_id, Student, Attendance.status, Attendance.source)
        .join(Student, Student.student_id == Registration.student_id)
        .outerjoin(
            Attendance,
            and_(
                Attendance.registration_id == Registration.registration_id,
                Attendance.class_date == lesson.class_date,
                Attendance.start_time == lesson.start_time,
            ),
        )
        .where(Registration.section_id == lesson.section_id, Registration.status == "Enrolled")
        .order_by(Student.last_name, Student.first_name, Student.student_id)
    )
    return AttendanceSheet(
        lesson=lesson,
        rows=[
            AttendanceRow(
                registration_id=reg_id,
                student_number=student.student_number,
                full_name=student.full_name,
                status=status,
                source=source,
            )
            for reg_id, student, status, source in rows.all()
        ],
    )


async def sheet(actor: UserOut, meeting_id: int, day: date) -> AttendanceSheet:
    async def operation(db: AsyncSession):
        return await _sheet(db, await _lesson(db, actor, meeting_id, day))

    return await transact(operation)


async def save(
    actor: UserOut, meeting_id: int, day: date, payload: list[AttendanceInput]
) -> AttendanceSheet:
    if day > _today():
        raise AppError(409, "CLASS_IN_FUTURE", "Attendance can't be taken before the class.")
    ids = [item.registration_id for item in payload]
    if len(set(ids)) != len(ids):
        raise AppError(422, "DUPLICATE_REGISTRATION", "Each registration may appear once.")

    async def operation(db: AsyncSession):
        lesson = await _lesson(db, actor, meeting_id, day)
        enrolled = set(
            await db.scalars(
                select(Registration.registration_id).where(
                    Registration.registration_id.in_(ids),
                    Registration.section_id == lesson.section_id,
                    Registration.status == "Enrolled",
                )
            )
        )
        if missing := set(ids) - enrolled:
            raise AppError(404, "NOT_ENROLLED", f"Not enrolled in this section: {sorted(missing)}.")
        key = {"class_date": day, "start_time": lesson.start_time}
        if cleared := [i.registration_id for i in payload if i.status is None]:
            await db.execute(
                delete(Attendance).where(
                    Attendance.registration_id.in_(cleared),
                    Attendance.class_date == day,
                    Attendance.start_time == lesson.start_time,
                )
            )
        if marks := [i for i in payload if i.status is not None]:
            statement = insert(Attendance).values(
                [
                    {
                        **key,
                        "registration_id": i.registration_id,
                        "end_time": lesson.end_time,
                        "status": i.status,
                        "source": "TEACHER",
                        "marked_by": actor.id,
                    }
                    for i in marks
                ]
            )
            await db.execute(
                statement.on_conflict_do_update(
                    index_elements=["registration_id", "class_date", "start_time"],
                    set_={
                        "status": statement.excluded.status,
                        "source": statement.excluded.source,
                        "end_time": statement.excluded.end_time,
                        "marked_by": statement.excluded.marked_by,
                        "marked_at": func.now(),
                    },
                )
            )
        # Recount "marked" for the response.
        return await _sheet(db, await _lesson(db, actor, meeting_id, day))

    return await transact(operation)


def course_attendance(section, course, records: list[Attendance]) -> CourseAttendance:
    counts = {s: sum(r.status == s for r in records) for s in ("PRESENT", "LATE", "ABSENT")}
    return CourseAttendance(
        section_id=section.section_id,
        course_code=course.course_code,
        course_title=course.course_title,
        present=counts["PRESENT"],
        late=counts["LATE"],
        absent=counts["ABSENT"],
        rate=round((counts["PRESENT"] + counts["LATE"]) * 100 / len(records), 1)
        if records
        else None,
        records=[AttendanceRecord.model_validate(r) for r in records],
    )


async def my_attendance(actor: UserOut) -> StudentAttendance:
    async def operation(db: AsyncSession):
        student = await student_repo.student_for_user(db, actor.id)
        rows = await db.execute(
            select(Registration, CourseSection, Course, Semester)
            .join(CourseSection, CourseSection.section_id == Registration.section_id)
            .join(Course, Course.course_id == CourseSection.course_id)
            .join(Semester, Semester.semester_id == Registration.semester_id)
            .where(
                Registration.student_id == student.student_id,
                Registration.status == "Enrolled",
            )
            .order_by(Semester.start_date.desc(), Course.course_code)
        )
        rows = rows.all()
        records: dict[int, list[Attendance]] = {}
        for record in await db.scalars(
            select(Attendance)
            .where(Attendance.registration_id.in_([r.registration_id for r, *_ in rows]))
            .order_by(Attendance.class_date.desc(), Attendance.start_time.desc())
        ):
            records.setdefault(record.registration_id, []).append(record)
        semesters: dict[int, SemesterAttendance] = {}
        for reg, section, course, semester in rows:
            semesters.setdefault(
                semester.semester_id,
                SemesterAttendance(
                    semester_id=semester.semester_id,
                    name=semester.name,
                    start_date=semester.start_date,
                    courses=[],
                ),
            ).courses.append(
                course_attendance(section, course, records.get(reg.registration_id, []))
            )
        return StudentAttendance(semesters=list(semesters.values()))

    return await transact(operation)


def _code_out(session: CheckInSession, now: datetime) -> CheckInCode:
    return CheckInCode(
        meeting_id=session.meeting_id,
        class_date=session.class_date,
        code=check_in_code(session.secret, now),
        rotates_in=CODE_PERIOD - int(now.timestamp()) % CODE_PERIOD,
        closes_at=session.closes_at,
    )


async def open_check_in(actor: UserOut, meeting_id: int, day: date, minutes: int) -> CheckInCode:
    now = _now()
    if day != now.date():
        raise AppError(409, "CHECK_IN_NOT_TODAY", "Check-in can only be opened for today's class.")

    async def operation(db: AsyncSession):
        await _lesson(db, actor, meeting_id, day)
        statement = insert(CheckInSession).values(
            meeting_id=meeting_id,
            class_date=day,
            secret=secrets.token_hex(32),
            opened_by=actor.id,
            closes_at=now + timedelta(minutes=minutes),
        )
        # Reopening extends the window but keeps the secret, so the projected code stays valid.
        session = await db.scalar(
            statement.on_conflict_do_update(
                index_elements=["meeting_id", "class_date"],
                set_={"closes_at": statement.excluded.closes_at, "opened_by": actor.id},
            ).returning(CheckInSession)
        )
        return _code_out(session, now)

    return await transact(operation)


async def close_check_in(actor: UserOut, meeting_id: int, day: date) -> None:
    async def operation(db: AsyncSession):
        await _lesson(db, actor, meeting_id, day)
        await db.execute(
            delete(CheckInSession).where(
                CheckInSession.meeting_id == meeting_id, CheckInSession.class_date == day
            )
        )

    await transact(operation)


async def current_check_in(actor: UserOut, meeting_id: int, day: date) -> CheckInCode | None:
    now = _now()

    async def operation(db: AsyncSession):
        await _lesson(db, actor, meeting_id, day)
        session = await db.scalar(
            select(CheckInSession).where(
                CheckInSession.meeting_id == meeting_id,
                CheckInSession.class_date == day,
                CheckInSession.closes_at > now,
            )
        )
        return _code_out(session, now) if session else None

    return await transact(operation)


async def check_in(actor: UserOut, code: str) -> CheckInResult:
    now = _now()
    throttle_key = f"check-in:{actor.id}"  # Shares the login-failure table; never an email.

    async def operation(db: AsyncSession):
        student = await student_repo.student_for_user(db, actor.id)
        failures, _ = await auth_repo.failure_counts(
            db, throttle_key, None, now - CHECK_IN_FAILURE_WINDOW
        )
        if failures >= MAX_CHECK_IN_FAILURES:
            return AppError(
                429, "TOO_MANY_ATTEMPTS", "Too many wrong codes. Ask the teacher to mark you."
            )
        rows = await db.execute(
            select(CheckInSession, SectionMeeting, Registration, Course)
            .join(SectionMeeting, SectionMeeting.id == CheckInSession.meeting_id)
            .join(
                Registration,
                and_(
                    Registration.section_id == SectionMeeting.section_id,
                    Registration.student_id == student.student_id,
                    Registration.status == "Enrolled",
                ),
            )
            .join(CourseSection, CourseSection.section_id == SectionMeeting.section_id)
            .join(Course, Course.course_id == CourseSection.course_id)
            .where(CheckInSession.class_date == now.date(), CheckInSession.closes_at > now)
        )
        rows = rows.all()
        if not rows:
            return AppError(
                404, "NO_OPEN_CHECK_IN", "None of your classes is taking check-ins now."
            )
        match = next((row for row in rows if _code_matches(row[0].secret, code, now)), None)
        if match is None:
            db.add(LoginFailure(email=throttle_key, ip=None))
            return AppError(422, "INVALID_CHECK_IN_CODE", "Wrong or expired code.")
        session, meeting, registration, course = match
        started = datetime.combine(session.class_date, meeting.start_time, now.tzinfo)
        # A mark the teacher already made (or an earlier check-in) is never overwritten.
        await db.execute(
            insert(Attendance)
            .values(
                registration_id=registration.registration_id,
                class_date=session.class_date,
                start_time=meeting.start_time,
                end_time=meeting.end_time,
                status="LATE" if now > started + LATE_AFTER else "PRESENT",
                source="SELF",
                marked_by=actor.id,
            )
            .on_conflict_do_nothing(index_elements=["registration_id", "class_date", "start_time"])
        )
        status = await db.scalar(
            select(Attendance.status).where(
                Attendance.registration_id == registration.registration_id,
                Attendance.class_date == session.class_date,
                Attendance.start_time == meeting.start_time,
            )
        )
        return CheckInResult(
            course_code=course.course_code, course_title=course.course_title, status=status
        )

    result = await transact(operation)
    if isinstance(result, AppError):
        raise result  # Returned, not raised, inside: the failure row must commit.
    return result
