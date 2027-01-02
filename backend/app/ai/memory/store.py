"""Long-lived conversation history. MongoDB holds the full copy."""

from collections import defaultdict
from datetime import timedelta
from typing import Any, Protocol

from pymongo import ASCENDING, DESCENDING
from pymongo.errors import PyMongoError

from app.ai.memory.models import ConversationKey, StorageError, Turn


class ConversationStore(Protocol):
    async def add(self, key: ConversationKey, turn: Turn) -> None: ...

    async def latest(self, key: ConversationKey, limit: int) -> list[Turn]:
        """The newest turns, returned oldest first."""
        ...

    async def delete(self, key: ConversationKey) -> bool: ...


class InMemoryConversationStore:
    """For tests and for running without Docker. Everything is lost on restart."""

    def __init__(self) -> None:
        self._turns: defaultdict[ConversationKey, list[Turn]] = defaultdict(list)

    async def add(self, key: ConversationKey, turn: Turn) -> None:
        self._turns[key].append(turn)

    async def latest(self, key: ConversationKey, limit: int) -> list[Turn]:
        return list(self._turns.get(key, []))[-limit:]

    async def delete(self, key: ConversationKey) -> bool:
        return self._turns.pop(key, None) is not None


class MongoConversationStore:
    """One document per turn, so a long conversation never becomes one huge document."""

    def __init__(self, collection: Any, keep_for: timedelta) -> None:
        self._collection = collection
        self._keep_for = keep_for

    async def prepare(self) -> None:
        await self._collection.create_index(
            [
                ("conversation_id", ASCENDING),
                ("user_id", ASCENDING),
                ("patient_id", ASCENDING),
                ("created_at", DESCENDING),
            ]
        )
        # MongoDB deletes each document by itself once expires_at has passed.
        await self._collection.create_index("expires_at", expireAfterSeconds=0)

    @staticmethod
    def _filter(key: ConversationKey) -> dict[str, str]:
        return {
            "conversation_id": str(key.conversation_id),
            "user_id": key.user_id,
            "patient_id": key.patient_id,
        }

    async def add(self, key: ConversationKey, turn: Turn) -> None:
        document = {
            "_id": str(turn.id),
            **self._filter(key),
            "question": turn.question,
            "answer": turn.answer,
            "cited_sources": turn.cited_sources,
            "created_at": turn.created_at,
            "expires_at": turn.created_at + self._keep_for,
        }
        try:
            await self._collection.insert_one(document)
        except PyMongoError as error:
            raise StorageError("Could not save the conversation turn.") from error

    async def latest(self, key: ConversationKey, limit: int) -> list[Turn]:
        try:
            newest_first = self._collection.find(self._filter(key)).sort("created_at", DESCENDING)
            documents = await newest_first.limit(limit).to_list()
        except PyMongoError as error:
            raise StorageError("Could not read the conversation.") from error
        return [Turn.model_validate({**d, "id": d["_id"]}) for d in reversed(documents)]

    async def delete(self, key: ConversationKey) -> bool:
        try:
            result = await self._collection.delete_many(self._filter(key))
        except PyMongoError as error:
            raise StorageError("Could not delete the conversation.") from error
        return result.deleted_count > 0
