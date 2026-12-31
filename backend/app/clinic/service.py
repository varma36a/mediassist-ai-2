"""The only door to patient data. Every caller must say which user is asking."""

import logging

from app.clinic.models import Patient, User
from app.clinic.repository import ClinicRepository

logger = logging.getLogger("mediassist.clinic")


class PatientNotFoundError(Exception):
    """No such patient, or this user may not see them. Callers cannot tell which."""


class ClinicService:
    def __init__(self, repository: ClinicRepository) -> None:
        self._repository = repository

    async def find_user(self, user_id: str) -> User | None:
        return await self._repository.get_user(user_id)

    async def get_patient(self, user: User, patient_id: str) -> Patient:
        if patient_id not in user.patient_ids:
            logger.warning("Patient access refused")
            raise PatientNotFoundError
        patient = await self._repository.get_patient(patient_id)
        if patient is None:
            raise PatientNotFoundError
        return patient
