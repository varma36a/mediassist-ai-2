"""Opens the databases when the app starts and closes them when it stops."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import timedelta

from pymongo import AsyncMongoClient
from pymongo.errors import PyMongoError
from redis.asyncio import Redis

from app.ai.memory.cache import RecentTurnsCache
from app.ai.memory.service import ConversationMemory
from app.ai.memory.store import InMemoryConversationStore, MongoConversationStore
from app.clinic.mongo import MongoClinicRepository
from app.clinic.repository import ClinicRepository, JsonClinicRepository
from app.core.config import Settings


@dataclass(frozen=True)
class Storage:
    clinic: ClinicRepository
    memory: ConversationMemory


@asynccontextmanager
async def open_storage(settings: Settings) -> AsyncIterator[Storage]:
    if settings.storage == "memory":
        yield Storage(
            clinic=JsonClinicRepository(settings.clinic_data_file),
            memory=ConversationMemory(
                InMemoryConversationStore(), None, settings.memory_recent_turns
            ),
        )
        return

    async with (
        AsyncMongoClient(settings.mongo_url, tz_aware=True, serverSelectionTimeoutMS=3000) as mongo,
        Redis.from_url(settings.redis_url, socket_timeout=1, socket_connect_timeout=1) as redis,
    ):
        database = mongo[settings.mongo_database]
        store = MongoConversationStore(
            database["conversation_turns"], timedelta(days=settings.memory_keep_days)
        )
        try:
            await store.prepare()
        except PyMongoError as error:
            raise RuntimeError("Cannot reach MongoDB. Is Docker running?") from error
        cache = RecentTurnsCache(
            redis, settings.memory_cache_minutes * 60, settings.memory_recent_turns
        )
        yield Storage(
            clinic=MongoClinicRepository(database),
            memory=ConversationMemory(store, cache, settings.memory_recent_turns),
        )
