"""Typed settings, read from environment variables or a local .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="MEDIASSIST_",
        env_file=".env",
        extra="ignore",
    )

    service_name: str = "mediassist-backend"
    version: str = "0.1.0"
    environment: Literal["development", "test", "staging", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # Any server that speaks the OpenAI API works here. Ours is a local Ollama.
    llm_base_url: str | None = None
    llm_model: str = "qwen3.5:4b"
    llm_timeout_seconds: float = Field(default=120, gt=0)

    clinic_data_file: Path = Path(__file__).parents[3] / "data" / "synthetic" / "clinic.json"
    # Tokens allowed for patient facts. Keep it well below the model server's own limit.
    context_token_budget: int = Field(default=1200, ge=100, le=8000)


@lru_cache
def get_settings() -> Settings:
    """Build Settings once per process, then reuse it (like a .NET singleton)."""
    return Settings()
