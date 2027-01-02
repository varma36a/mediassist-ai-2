"""Shared building blocks for endpoints (compare service registrations in Program.cs)."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer
from openai import AsyncOpenAI
from pydantic import Field, StringConstraints

from app.ai.client import create_client
from app.ai.context.builder import PatientContextBuilder
from app.ai.context.manager import ContextManager
from app.ai.context.prompts import PromptManager
from app.ai.context.tokens import TokenManager
from app.ai.context.validator import ContextValidator
from app.ai.memory.service import ConversationMemory
from app.ai.patient_assistant import PatientAssistant
from app.clinic.models import User
from app.clinic.service import ClinicService
from app.core.config import Settings, get_settings
from app.identity.service import IdentityService
from app.identity.tokens import InvalidTokenError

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


def get_clinic(request: Request) -> ClinicService:
    return ClinicService(request.app.state.storage.clinic)


def get_memory(request: Request) -> ConversationMemory:
    return request.app.state.storage.memory


ClinicDep = Annotated[ClinicService, Depends(get_clinic)]


def get_identity(request: Request) -> IdentityService:
    return request.app.state.storage.identity


IdentityDep = Annotated[IdentityService, Depends(get_identity)]

# Reads "Authorization: Bearer ..." and adds the Authorize button to the docs page.
_bearer = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")


async def get_current_user(identity: IdentityDep, token: Annotated[str, Depends(_bearer)]) -> User:
    """Who is calling? 401 if we do not know."""
    try:
        return await identity.current_user(token)
    except InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None


UserDep = Annotated[User, Depends(get_current_user)]


async def get_doctor(user: UserDep) -> User:
    """May this kind of user do this? 403 if not. Patient access is checked separately."""
    if user.role != "doctor":
        raise HTTPException(status_code=403, detail="Only doctors can use this.")
    return user


def get_patient_assistant(settings: SettingsDep) -> PatientAssistant:
    tokens = TokenManager(settings.context_token_budget)
    return PatientAssistant(
        PatientContextBuilder(),
        ContextManager(tokens, ContextValidator()),
        PromptManager(TokenManager(settings.memory_token_budget)),
    )


MemoryDep = Annotated[ConversationMemory, Depends(get_memory)]
LLMClientDep = Annotated[AsyncOpenAI, Depends(get_llm_client)]
DoctorDep = Annotated[User, Depends(get_doctor)]
AssistantDep = Annotated[PatientAssistant, Depends(get_patient_assistant)]
