"""Shared building blocks for endpoints (compare service registrations in Program.cs)."""

from collections.abc import AsyncIterator
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends, Header, HTTPException
from openai import AsyncOpenAI
from pydantic import Field, StringConstraints

from app.ai.client import create_client
from app.ai.context.builder import PatientContextBuilder
from app.ai.context.manager import ContextManager
from app.ai.context.prompts import PromptManager
from app.ai.context.tokens import TokenManager
from app.ai.context.validator import ContextValidator
from app.ai.patient_assistant import PatientAssistant
from app.clinic.models import User
from app.clinic.repository import JsonClinicRepository
from app.clinic.service import ClinicService
from app.core.config import Settings, get_settings

SettingsDep = Annotated[Settings, Depends(get_settings)]

Question = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=3, max_length=500),
    Field(description="Never enter real patient details."),
]


async def get_llm_client(settings: SettingsDep) -> AsyncIterator[AsyncOpenAI]:
    """Open a client for this request and always close it, like `await using` in C#."""
    async with create_client(settings) as client:
        yield client


@lru_cache
def _repository(path: Path) -> JsonClinicRepository:
    return JsonClinicRepository(path)


def get_clinic(settings: SettingsDep) -> ClinicService:
    return ClinicService(_repository(settings.clinic_data_file))


ClinicDep = Annotated[ClinicService, Depends(get_clinic)]


async def get_current_user(
    settings: SettingsDep,
    clinic: ClinicDep,
    x_demo_user: Annotated[str | None, Header(description="dr-rao or dr-lee")] = None,
) -> User:
    """DEMO ONLY: trusts a header. Real sign-in (JWT) replaces this in Phase 3."""
    if settings.environment not in ("development", "test"):
        raise HTTPException(status_code=503, detail="Sign-in is not available yet.")
    user = await clinic.find_user(x_demo_user) if x_demo_user else None
    if user is None:
        raise HTTPException(status_code=401, detail="Send a valid X-Demo-User header.")
    return user


def get_patient_assistant(settings: SettingsDep) -> PatientAssistant:
    tokens = TokenManager(settings.context_token_budget)
    return PatientAssistant(
        PatientContextBuilder(), ContextManager(tokens, ContextValidator()), PromptManager()
    )


LLMClientDep = Annotated[AsyncOpenAI, Depends(get_llm_client)]
UserDep = Annotated[User, Depends(get_current_user)]
AssistantDep = Annotated[PatientAssistant, Depends(get_patient_assistant)]
