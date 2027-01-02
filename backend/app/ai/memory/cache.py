"""Short-term memory: the latest turns, kept in Redis for a limited time."""

from redis.asyncio import Redis

from app.ai.memory.models import ConversationKey, Turn


class RecentTurnsCache:
    def __init__(self, redis: Redis, ttl_seconds: int, max_turns: int) -> None:
        self._redis = redis
        self._ttl = ttl_seconds
        self._max_turns = max_turns

    @staticmethod
    def _name(key: ConversationKey) -> str:
        return f"mediassist:turns:{key.user_id}:{key.patient_id}:{key.conversation_id}"

    async def get(self, key: ConversationKey) -> list[Turn]:
        """Empty means "not cached". It does not mean "no conversation"."""
        rows = await self._redis.lrange(self._name(key), 0, -1)
        return [Turn.model_validate_json(row) for row in rows]

    async def fill(self, key: ConversationKey, turns: list[Turn]) -> None:
        name = self._name(key)
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.delete(name)
            pipe.rpush(name, *(turn.model_dump_json() for turn in turns[-self._max_turns :]))
            pipe.expire(name, self._ttl)
            await pipe.execute()

    async def add_if_cached(self, key: ConversationKey, turn: Turn) -> None:
        """RPUSHX adds only to an existing list.

        If the list has expired, starting a new one here would hold this turn alone and
        look complete. Doing nothing lets the next read refill it from MongoDB.
        """
        name = self._name(key)
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.rpushx(name, turn.model_dump_json())
            pipe.ltrim(name, -self._max_turns, -1)
            pipe.expire(name, self._ttl)
            await pipe.execute()

    async def delete(self, key: ConversationKey) -> None:
        await self._redis.delete(self._name(key))
