"""Questions about one patient."""

import time
from datetime import date
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from app.ai.context.models import AssembledContext, OmitReason, Section
from app.ai.context.prompts import PATIENT_PROMPT_VERSION
from app.api.dependencies import (
    AssistantDep,
    ClinicDep,
    LLMClientDep,
    Question,
    SettingsDep,
    UserDep,
)
from app.clinic.models import PatientId
from app.core.logging import request_id_var

router = APIRouter(prefix="/api/v1/patients/{patient_id}", tags=["patients"])


class PatientQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Question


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


class PatientAnswerResponse(BaseModel):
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


@router.post("/context")
async def preview_context(
    patient_id: PatientId,
    body: PatientQuestion,
    user: UserDep,
    clinic: ClinicDep,
    assistant: AssistantDep,
    settings: SettingsDep,
) -> ContextPreview:
    """Show what the model WOULD see. The model is not called."""
    patient = await clinic.get_patient(user, patient_id)
    context = assistant.build_context(patient, body.question)
    return ContextPreview(text=context.text, **_report(context, settings.context_token_budget))


@router.post("/ask")
async def ask_about_patient(
    patient_id: PatientId,
    body: PatientQuestion,
    user: UserDep,
    clinic: ClinicDep,
    assistant: AssistantDep,
    client: LLMClientDep,
    settings: SettingsDep,
) -> PatientAnswerResponse:
    started = time.perf_counter()
    patient = await clinic.get_patient(user, patient_id)
    answer = await assistant.answer(client, settings.llm_model, patient, body.question)
    return PatientAnswerResponse(
        answer=answer.text,
        cited_sources=answer.cited,
        warnings=answer.warnings,
        context=ContextReport(**_report(answer.context, settings.context_token_budget)),
        actual_prompt_tokens=answer.actual_prompt_tokens,
        prompt_version=PATIENT_PROMPT_VERSION,
        model=settings.llm_model,
        duration_ms=round((time.perf_counter() - started) * 1000),
        request_id=request_id_var.get(),
    )
