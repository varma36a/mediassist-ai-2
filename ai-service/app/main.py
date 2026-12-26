"""Composition root: builds the FastAPI application (compare Program.cs)."""

from fastapi import FastAPI

from app.api.system import router as system_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.middleware import request_context_middleware


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(title="MediAssist AI Service", version=settings.version)
    app.middleware("http")(request_context_middleware)
    app.include_router(system_router)
    return app


app = create_app()
