"""Patient records. This is the authoritative data; the AI only ever reads it."""

from datetime import date
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

# Only synthetic IDs are accepted, so a real patient number cannot be loaded or requested.
PatientId = Annotated[str, StringConstraints(pattern=r"^SYN-\d{4}$")]


Role = Literal["doctor", "receptionist"]


class Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class DatedRecord(Record):
    id: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}-\d{3}$")]
    recorded_on: date


class Condition(DatedRecord):
    name: str
    status: Literal["active", "resolved"]


class Allergy(DatedRecord):
    substance: str
    reaction: str
    severity: Literal["mild", "moderate", "severe"]


class Medication(DatedRecord):
    name: str
    instructions: str
    status: Literal["active", "stopped"]


class LabResult(DatedRecord):
    name: str
    value: str
    unit: str


class Consultation(DatedRecord):
    summary: str


class Patient(Record):
    id: PatientId
    name: str
    birth_year: int
    sex: Literal["female", "male", "other", "unknown"]
    # "Nobody asked" and "asked, and there are none" are very different facts.
    allergy_status: Literal["recorded", "none_known", "not_recorded"]
    conditions: tuple[Condition, ...]
    allergies: tuple[Allergy, ...]
    medications: tuple[Medication, ...]
    lab_results: tuple[LabResult, ...]
    consultations: tuple[Consultation, ...]

    @model_validator(mode="after")
    def allergy_status_matches_list(self) -> Self:
        if (self.allergy_status == "recorded") != bool(self.allergies):
            raise ValueError("allergy_status does not match the allergy list")
        return self


class User(Record):
    id: str
    name: str
    role: Role
    patient_ids: frozenset[PatientId]
