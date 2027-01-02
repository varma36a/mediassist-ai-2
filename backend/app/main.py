"""Composition root: builds the FastAPI application (compare Program.cs)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.errors import register_error_handlers
from app.api.patients import router as patients_router
from app.api.system import router as system_router
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.core.middleware import request_context_middleware
from app.storage import open_storage


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Before yield: startup. After yield: shutdown. Compare IHostedService.
        async with open_storage(settings) as storage:
            app.state.storage = storage
            yield

    app = FastAPI(title="MediAssist AI", version=settings.version, lifespan=lifespan)
    app.middleware("http")(request_context_middleware)
    register_error_handlers(app)
    app.include_router(system_router)
    app.include_router(auth_router)
    app.include_router(chat_router)
    app.include_router(patients_router)
    return app


app = create_app()
