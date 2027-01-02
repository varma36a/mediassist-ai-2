"""Where records are stored. This one reads a JSON file; see mongo.py for the other."""

from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

from app.clinic.models import Patient, User


class ClinicRepository(Protocol):
    """Compare IClinicRepository. A class matches by having these methods."""

    async def get_user(self, user_id: str) -> User | None: ...

    async def get_patient(self, patient_id: str) -> Patient | None: ...


class ClinicFile(BaseModel):
    users: list[User]
    patients: list[Patient]


def read_clinic_file(path: Path) -> ClinicFile:
    return ClinicFile.model_validate_json(path.read_text(encoding="utf-8"))


class JsonClinicRepository:
    def __init__(self, path: Path) -> None:
        data = read_clinic_file(path)
        self._users = {user.id: user for user in data.users}
        self._patients = {patient.id: patient for patient in data.patients}

    async def get_user(self, user_id: str) -> User | None:
        return self._users.get(user_id)

    async def get_patient(self, patient_id: str) -> Patient | None:
        return self._patients.get(patient_id)
