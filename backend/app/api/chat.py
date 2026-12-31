"""The general medical information chatbot. It has no access to patient data."""

import time
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from app.ai.client import ask
from app.api.dependencies import LLMClientDep, Question, SettingsDep
from app.core.logging import request_id_var

router = APIRouter(prefix="/api/v1", tags=["chat"])


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Question


class ChatResponse(BaseModel):
    answer: str
    ai_generated: Literal[True] = True
    notice: str = "AI-generated general information. Not medical advice."
    model: str
    duration_ms: int
    request_id: str


@router.post("/chat")
async def chat(
    body: ChatRequest,
    settings: SettingsDep,
    client: LLMClientDep,
) -> ChatResponse:
    started = time.perf_counter()
    answer = await ask(client, settings.llm_model, body.question)
    return ChatResponse(
        answer=answer,
        model=settings.llm_model,
        duration_ms=round((time.perf_counter() - started) * 1000),
        request_id=request_id_var.get(),
    )
