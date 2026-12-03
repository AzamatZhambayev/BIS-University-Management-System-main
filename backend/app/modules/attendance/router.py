from datetime import date
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query

from app.api.deps import StudentActor, roles
from app.modules.attendance import service
from app.modules.attendance.schemas import (
    AttendanceInput,
    AttendanceSheet,
    CheckInCode,
    CheckInInput,
    CheckInOpen,
    CheckInResult,
    ClassOut,
    StudentAttendance,
)
from app.modules.auth.schemas import UserOut

router = APIRouter(tags=["Attendance"])
Teacher = Annotated[UserOut, Depends(roles("TEACHER"))]
ClassDate = Annotated[date, Query(alias="date")]


@router.get("/attendance/classes", response_model=list[ClassOut])
async def my_classes(user: Teacher, day: ClassDate):
    return await service.classes_on(user, day)


@router.get("/attendance/classes/{meeting_id}", response_model=AttendanceSheet)
async def attendance_sheet(meeting_id: int, user: Teacher, day: ClassDate):
    return await service.sheet(user, meeting_id, day)


@router.patch("/attendance/classes/{meeting_id}", response_model=AttendanceSheet)
async def save_attendance(
    meeting_id: int,
    user: Teacher,
    day: ClassDate,
    payload: list[AttendanceInput] = Body(min_length=1, max_length=500),
):
    return await service.save(user, meeting_id, day, payload)


@router.post("/attendance/classes/{meeting_id}/check-in", response_model=CheckInCode)
async def open_check_in(meeting_id: int, user: Teacher, day: ClassDate, payload: CheckInOpen):
    return await service.open_check_in(user, meeting_id, day, payload.minutes)


@router.get("/attendance/classes/{meeting_id}/check-in", response_model=CheckInCode | None)
async def current_check_in(meeting_id: int, user: Teacher, day: ClassDate):
    return await service.current_check_in(user, meeting_id, day)


@router.delete("/attendance/classes/{meeting_id}/check-in")
async def close_check_in(meeting_id: int, user: Teacher, day: ClassDate):
    await service.close_check_in(user, meeting_id, day)
    return {"message": "Check-in closed."}


@router.post("/students/me/attendance/check-in", response_model=CheckInResult)
async def check_in(user: StudentActor, payload: CheckInInput):
    return await service.check_in(user, payload.code)


@router.get("/students/me/attendance", response_model=StudentAttendance)
async def my_attendance(user: StudentActor):
    return await service.my_attendance(user)
