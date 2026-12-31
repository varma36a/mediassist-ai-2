"""Composition root: builds the FastAPI application (compare Program.cs)."""

from fastapi import FastAPI

from app.ai.client import LLMError
from app.api.chat import handle_llm_error
from app.api.chat import router as chat_router
from app.api.system import router as system_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.middleware import request_context_middleware


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(title="MediAssist AI", version=settings.version)
    app.middleware("http")(request_context_middleware)
    app.add_exception_handler(LLMError, handle_llm_error)
    app.include_router(system_router)
    app.include_router(chat_router)
    return app


app = create_app()
