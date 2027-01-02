"""One question and its draft answer. Derived data: never a medical record."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


@dataclass(frozen=True)
class ConversationKey:
    """All three parts must match, so nobody can read a conversation by guessing its ID."""

    conversation_id: UUID
    user_id: str
    patient_id: str


class Turn(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID = Field(default_factory=uuid4)
    question: str
    answer: str
    cited_sources: list[str]
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class StorageError(Exception):
    """The database could not do its job."""


class ConversationNotFoundError(Exception):
    """No such conversation for this user and patient."""
