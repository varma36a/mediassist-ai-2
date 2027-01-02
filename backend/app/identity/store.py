"""Password hashes, kept apart from user details so they are never loaded by accident."""

from typing import Any, Protocol


class CredentialStore(Protocol):
    async def get_hash(self, user_id: str) -> str | None: ...


class InMemoryCredentialStore:
    def __init__(self, hashes: dict[str, str]) -> None:
        self._hashes = hashes

    async def get_hash(self, user_id: str) -> str | None:
        return self._hashes.get(user_id)


class MongoCredentialStore:
    def __init__(self, collection: Any) -> None:
        self._collection = collection

    async def get_hash(self, user_id: str) -> str | None:
        document = await self._collection.find_one({"_id": user_id})
        return document["password_hash"] if document else None

    async def save(self, user_id: str, password_hash: str) -> None:
        document = {"_id": user_id, "password_hash": password_hash}
        await self._collection.replace_one({"_id": user_id}, document, upsert=True)
