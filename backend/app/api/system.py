"""Operational endpoints. They contain no patient data."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.config import Settings, get_settings

router = APIRouter(tags=["system"])


class LivenessResponse(BaseModel):
    status: Literal["alive"] = "alive"


class ServiceInfoResponse(BaseModel):
    service: str
    version: str
    environment: str


@router.get("/health/live")
async def live() -> LivenessResponse:
    """Is the process running? Deliberately checks no dependencies."""
    return LivenessResponse()


@router.get("/api/v1/info")
async def info(settings: Annotated[Settings, Depends(get_settings)]) -> ServiceInfoResponse:
    return ServiceInfoResponse(
        service=settings.service_name,
        version=settings.version,
        environment=settings.environment,
    )
