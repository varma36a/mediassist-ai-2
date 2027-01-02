"""Questions about one patient."""

import logging
import time
from datetime import date
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.ai.context.models import AssembledContext, OmitReason, Section
from app.ai.context.prompts import PATIENT_PROMPT_VERSION
from app.ai.memory.models import ConversationKey, StorageError, Turn
from app.api.dependencies import (
    AssistantDep,
    ClinicDep,
    DoctorDep,
    LLMClientDep,
    MemoryDep,
    Question,
    SettingsDep,
)
from app.clinic.models import PatientId, User
from app.core.logging import request_id_var

logger = logging.getLogger("mediassist.patients")
router = APIRouter(prefix="/api/v1/patients/{patient_id}", tags=["patients"])


class PatientQuestion(BaseModel):
    # Without this example, the docs page fills in a made-up conversation_id.
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"examples": [{"question": "What was the latest HbA1c result?"}]},
    )

    question: Question
    conversation_id: UUID | None = Field(
        default=None, description="Leave out to start a new conversation."
    )


class Source(BaseModel):
    id: str
    section: Section
    recorded_on: date | None
    text: str


class OmittedSource(BaseModel):
    id: str
    section: Section
    reason: OmitReason


class ContextReport(BaseModel):
    included: list[Source]
    omitted: list[OmittedSource]
    estimated_tokens: int
    token_budget: int


class ContextPreview(ContextReport):
    text: str
    conversation_text: str


class PatientAnswerResponse(BaseModel):
    conversation_id: UUID
    answer: str
    status: Literal["draft"] = "draft"
    ai_generated: Literal[True] = True
    notice: str = "AI-generated draft. A clinician must check it against the record."
    cited_sources: list[str]
    warnings: list[str]
    context: ContextReport
    actual_prompt_tokens: int | None
    prompt_version: str
    model: str
    duration_ms: int
    request_id: str


def _report(context: AssembledContext, budget: int) -> dict:
    return {
        "included": [
            Source(id=i.source_id, section=i.section, recorded_on=i.recorded_on, text=i.text)
            for i in context.included
        ],
        "omitted": [
            OmittedSource(id=i.source_id, section=i.section, reason=reason)
            for i, reason in context.omitted
        ],
        "estimated_tokens": context.estimated_tokens,
        "token_budget": budget,
    }


async def _recent_turns(
    memory: MemoryDep, user: User, patient_id: str, conversation_id: UUID | None
) -> list[Turn]:
    if conversation_id is None:
        return []
    return await memory.recent(ConversationKey(conversation_id, user.id, patient_id))


@router.post("/context")
async def preview_context(
    patient_id: PatientId,
    body: PatientQuestion,
    user: DoctorDep,
    clinic: ClinicDep,
    memory: MemoryDep,
    assistant: AssistantDep,
    settings: SettingsDep,
) -> ContextPreview:
    """Show what the model WOULD see. The model is not called and nothing is saved."""
    patient = await clinic.get_patient(user, patient_id)
    turns = await _recent_turns(memory, user, patient_id, body.conversation_id)
    context = assistant.build_context(patient, body.question, turns)
    return ContextPreview(
        text=context.text,
        conversation_text=assistant.conversation_text(turns),
        **_report(context, settings.context_token_budget),
    )


@router.post("/ask")
async def ask_about_patient(
    patient_id: PatientId,
    body: PatientQuestion,
    user: DoctorDep,
    clinic: ClinicDep,
    memory: MemoryDep,
    assistant: AssistantDep,
    client: LLMClientDep,
    settings: SettingsDep,
) -> PatientAnswerResponse:
    started = time.perf_counter()
    # Permission first, every time: access may have been removed since the last question.
    patient = await clinic.get_patient(user, patient_id)
    turns = await _recent_turns(memory, user, patient_id, body.conversation_id)
    answer = await assistant.answer(client, settings.llm_model, patient, body.question, turns)

    conversation_id = body.conversation_id or uuid4()
    warnings = list(answer.warnings)
    try:
        await memory.remember(
            ConversationKey(conversation_id, user.id, patient_id),
            Turn(question=body.question, answer=answer.text, cited_sources=answer.cited),
        )
    except StorageError as error:
        logger.error("Turn not saved: %s", error)
        warnings.append("This answer was not saved, so follow-up questions will not know it.")

    return PatientAnswerResponse(
        conversation_id=conversation_id,
        answer=answer.text,
        cited_sources=answer.cited,
        warnings=warnings,
        context=ContextReport(**_report(answer.context, settings.context_token_budget)),
        actual_prompt_tokens=answer.actual_prompt_tokens,
        prompt_version=PATIENT_PROMPT_VERSION,
        model=settings.llm_model,
        duration_ms=round((time.perf_counter() - started) * 1000),
        request_id=request_id_var.get(),
    )


@router.get("/conversations/{conversation_id}")
async def read_conversation(
    patient_id: PatientId,
    conversation_id: UUID,
    user: DoctorDep,
    clinic: ClinicDep,
    memory: MemoryDep,
) -> list[Turn]:
    await clinic.get_patient(user, patient_id)
    return await memory.history(ConversationKey(conversation_id, user.id, patient_id))


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(
    patient_id: PatientId,
    conversation_id: UUID,
    user: DoctorDep,
    clinic: ClinicDep,
    memory: MemoryDep,
) -> None:
    await clinic.get_patient(user, patient_id)
    await memory.forget(ConversationKey(conversation_id, user.id, patient_id))
