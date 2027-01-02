"""Turns known failures into safe HTTP answers. Details go to the log only."""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError

from app.ai.client import LLMError
from app.ai.context.models import ContextError
from app.ai.memory.models import ConversationNotFoundError, StorageError
from app.clinic.service import PatientNotFoundError
from app.core.logging import request_id_var

logger = logging.getLogger("mediassist.errors")


def _problem(status: int, title: str, detail: str) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        media_type="application/problem+json",
        content={
            "title": title,
            "status": status,
            "detail": detail,
            "request_id": request_id_var.get(),
        },
    )


async def handle_llm_error(request: Request, error: Exception) -> JSONResponse:
    logger.warning("Model call failed: %s", error)
    return _problem(503, "AI model unavailable", "The AI model could not answer. Please try again.")


async def handle_context_error(request: Request, error: Exception) -> JSONResponse:
    logger.error("Context refused: %s", error)
    return _problem(500, "Context not safe to use", "The patient context failed a safety check.")


async def handle_patient_not_found(request: Request, error: Exception) -> JSONResponse:
    return _problem(404, "Patient not found", "No patient you can access has this ID.")


async def handle_conversation_not_found(request: Request, error: Exception) -> JSONResponse:
    return _problem(404, "Conversation not found", "No conversation you can access has this ID.")


async def handle_storage_error(request: Request, error: Exception) -> JSONResponse:
    logger.error("Storage failed: %s", type(error).__name__)
    return _problem(503, "Storage unavailable", "Stored data is unavailable. Please try again.")


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(LLMError, handle_llm_error)
    app.add_exception_handler(ContextError, handle_context_error)
    app.add_exception_handler(PatientNotFoundError, handle_patient_not_found)
    app.add_exception_handler(ConversationNotFoundError, handle_conversation_not_found)
    app.add_exception_handler(StorageError, handle_storage_error)
    app.add_exception_handler(PyMongoError, handle_storage_error)
