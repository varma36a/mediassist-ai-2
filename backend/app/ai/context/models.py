"""The shapes that move through the context engine."""

from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum


class Section(StrEnum):
    PROFILE = "profile"
    ALLERGIES = "allergies"
    CONDITIONS = "conditions"
    MEDICATIONS = "medications"
    LAB_RESULTS = "lab_results"
    CONSULTATIONS = "consultations"


class OmitReason(StrEnum):
    NOT_RELEVANT = "not_relevant"
    NO_SPACE = "no_space"


@dataclass(frozen=True)
class ContextItem:
    """One fact, with where it came from (its provenance)."""

    source_id: str
    patient_id: str
    section: Section
    text: str
    recorded_on: date | None = None
    current: bool = True
    required: bool = False


@dataclass(frozen=True)
class AssembledContext:
    patient_id: str
    included: list[ContextItem]
    omitted: list[tuple[ContextItem, OmitReason]] = field(default_factory=list)
    text: str = ""
    estimated_tokens: int = 0


class ContextError(Exception):
    """The context is not safe to send. We stop rather than send it."""
