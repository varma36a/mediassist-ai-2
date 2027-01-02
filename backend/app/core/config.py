"""Typed settings, read from environment variables or a local .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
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

    # "memory" needs nothing installed. "database" uses MongoDB and Redis.
    storage: Literal["memory", "database"] = "memory"
    mongo_url: str = "mongodb://127.0.0.1:27018"
    mongo_database: str = "mediassist"
    redis_url: str = "redis://127.0.0.1:6380/0"

    memory_recent_turns: int = Field(default=6, ge=1, le=20)
    memory_token_budget: int = Field(default=400, ge=50, le=4000)
    memory_cache_minutes: int = Field(default=30, ge=1)
    memory_keep_days: int = Field(default=30, ge=1)

    # SecretStr hides the value if the settings are ever printed or logged.
    jwt_secret: SecretStr | None = Field(default=None, min_length=32)
    token_minutes: int = Field(default=30, ge=1, le=720)
    # Shared password for the invented users. Development and test only.
    demo_password: SecretStr | None = Field(default=None, min_length=8)


@lru_cache
def get_settings() -> Settings:
    """Build Settings once per process, then reuse it (like a .NET singleton)."""
    return Settings()
