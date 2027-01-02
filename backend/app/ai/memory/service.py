"""Remembers conversations: Redis for speed, the store for truth."""

import logging

from redis.exceptions import RedisError

from app.ai.memory.cache import RecentTurnsCache
from app.ai.memory.models import ConversationKey, ConversationNotFoundError, StorageError, Turn
from app.ai.memory.store import ConversationStore

logger = logging.getLogger("mediassist.memory")

MAX_HISTORY = 100


class ConversationMemory:
    def __init__(
        self, store: ConversationStore, cache: RecentTurnsCache | None, recent_turns: int
    ) -> None:
        self._store = store
        self._cache = cache
        self._recent_turns = recent_turns

    async def recent(self, key: ConversationKey) -> list[Turn]:
        """The last few turns, oldest first. Raises if the conversation does not exist."""
        if self._cache:
            try:
                if cached := await self._cache.get(key):
                    return cached
            except RedisError:
                logger.warning("Cache read failed; using the database")

        turns = await self._store.latest(key, self._recent_turns)
        if not turns:
            raise ConversationNotFoundError

        if self._cache:
            try:
                await self._cache.fill(key, turns)
            except RedisError:
                logger.warning("Cache fill failed")
        return turns

    async def remember(self, key: ConversationKey, turn: Turn) -> None:
        await self._store.add(key, turn)  # the truth first, then the fast copy
        if self._cache:
            try:
                await self._cache.add_if_cached(key, turn)
            except RedisError:
                logger.warning("Cache update failed")

    async def history(self, key: ConversationKey) -> list[Turn]:
        turns = await self._store.latest(key, MAX_HISTORY)
        if not turns:
            raise ConversationNotFoundError
        return turns

    async def forget(self, key: ConversationKey) -> None:
        if self._cache:
            try:
                await self._cache.delete(key)
            except RedisError as error:
                # Saying "deleted" while a copy remains would be untrue, so stop here.
                raise StorageError("Could not clear the cached conversation.") from error
        if not await self._store.delete(key):
            raise ConversationNotFoundError
