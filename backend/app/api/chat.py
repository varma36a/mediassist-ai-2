"""The general medical information chatbot. It has no access to patient data."""

import logging
import time
from collections.abc import AsyncIterator
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from openai import AsyncOpenAI
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.ai.client import ask, create_client
from app.core.config import Settings, get_settings
from app.core.logging import request_id_var

logger = logging.getLogger("mediassist.chat")
router = APIRouter(prefix="/api/v1", tags=["chat"])

SettingsDep = Annotated[Settings, Depends(get_settings)]


async def get_llm_client(settings: SettingsDep) -> AsyncIterator[AsyncOpenAI]:
    """Open a client for this request and always close it, like `await using` in C#."""
    async with create_client(settings) as client:
        yield client


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=3, max_length=500),
        Field(
            description="A general medical question. Never enter real patient details.",
            examples=["What does an HbA1c test measure?"],
        ),
    ]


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
    client: Annotated[AsyncOpenAI, Depends(get_llm_client)],
) -> ChatResponse:
    started = time.perf_counter()
    answer = await ask(client, settings.llm_model, body.question)
    return ChatResponse(
        answer=answer,
        model=settings.llm_model,
        duration_ms=round((time.perf_counter() - started) * 1000),
        request_id=request_id_var.get(),
    )


async def handle_llm_error(request: Request, error: Exception) -> JSONResponse:
    """Log the reason for us; give the caller a calm, generic answer."""
    logger.warning("Model call failed: %s", error)
    return JSONResponse(
        status_code=503,
        media_type="application/problem+json",
        content={
            "title": "AI model unavailable",
            "status": 503,
            "detail": "The AI model could not answer. Please try again.",
            "request_id": request_id_var.get(),
        },
    )
