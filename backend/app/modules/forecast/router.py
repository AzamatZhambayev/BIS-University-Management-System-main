from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import StudentActor
from app.modules.forecast import service
from app.modules.forecast.schemas import Forecast, ForecastRequest, SectionTargets

router = APIRouter(prefix="/students/me/forecast", tags=["Forecast"])


@router.post("", response_model=Forecast)
async def what_if(payload: ForecastRequest, user: StudentActor):
    """Projected GPA if the given marks were achieved. Nothing is saved."""
    return await service.forecast(user, payload)


@router.get("/sections/{section_id}", response_model=SectionTargets)
async def targets(
    section_id: int,
    user: StudentActor,
    attestation_1: Annotated[float | None, Query(ge=0, le=30)] = None,
    attestation_2: Annotated[float | None, Query(ge=0, le=30)] = None,
):
    """Final-exam mark needed for each letter grade in one of the student's sections."""
    return await service.section_targets(user, section_id, attestation_1, attestation_2)
