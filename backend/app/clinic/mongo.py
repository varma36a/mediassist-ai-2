"""MongoDB version of the clinic repository. Same methods, so nothing else changes."""

from typing import Any

from app.clinic.models import Patient, User


def to_document(model: Patient | User) -> dict[str, Any]:
    """MongoDB calls the key `_id`. Dates become ISO text, as in the JSON file."""
    document = model.model_dump(mode="json")
    document["_id"] = document.pop("id")
    return document


def _without_mongo_id(document: dict[str, Any]) -> dict[str, Any]:
    rest = {name: value for name, value in document.items() if name != "_id"}
    return {"id": document["_id"], **rest}


class MongoClinicRepository:
    def __init__(self, database: Any) -> None:
        self._users = database["users"]
        self._patients = database["patients"]

    async def get_user(self, user_id: str) -> User | None:
        document = await self._users.find_one({"_id": user_id})
        return User.model_validate(_without_mongo_id(document)) if document else None

    async def get_patient(self, patient_id: str) -> Patient | None:
        document = await self._patients.find_one({"_id": patient_id})
        return Patient.model_validate(_without_mongo_id(document)) if document else None

    async def save_all(self, users: list[User], patients: list[Patient]) -> None:
        """Insert or replace by ID, so running it twice is harmless."""
        for collection, models in ((self._users, users), (self._patients, patients)):
            for model in models:
                document = to_document(model)
                await collection.replace_one({"_id": document["_id"]}, document, upsert=True)
