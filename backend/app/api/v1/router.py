from fastapi import APIRouter

from app.common.schemas import ErrorResponse
from app.modules.attendance.router import router as attendance_router
from app.modules.auth.router import router as auth_router
from app.modules.auth.router import users_router
from app.modules.chat.router import router as chat_router
from app.modules.courses.router import router as courses_router
from app.modules.forecast.router import router as forecast_router
from app.modules.grades.router import router as grades_router
from app.modules.materials.router import router as materials_router
from app.modules.messaging.router import router as messaging_router
from app.modules.news.router import router as news_router
from app.modules.registrations.router import router as registrations_router
from app.modules.rooms.router import router as rooms_router
from app.modules.schedules.router import router as schedules_router
from app.modules.sections.router import router as sections_router
from app.modules.semesters.router import router as semesters_router
from app.modules.students.router import router as students_router

router = APIRouter(
    prefix="/api/v1",
    responses={code: {"model": ErrorResponse} for code in (400, 401, 403, 404, 409, 422, 503)},
)
for module_router in (
    auth_router,
    users_router,
    students_router,
    courses_router,
    semesters_router,
    rooms_router,
    sections_router,
    registrations_router,
    schedules_router,
    chat_router,
    messaging_router,
    grades_router,
    forecast_router,
    attendance_router,
    news_router,
    materials_router,
):
    router.include_router(module_router)
