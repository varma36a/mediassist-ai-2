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
from app.clinic.repository import ClinicRepository, JsonClinicRepository, read_clinic_file
from app.core.config import Settings
from app.identity.passwords import hash_password
from app.identity.service import IdentityService
from app.identity.store import CredentialStore, InMemoryCredentialStore, MongoCredentialStore
from app.identity.tokens import TokenService


@dataclass(frozen=True)
class Storage:
    clinic: ClinicRepository
    memory: ConversationMemory
    identity: IdentityService


def _demo_credentials(settings: Settings) -> InMemoryCredentialStore:
    if settings.demo_password is None:
        return InMemoryCredentialStore({})  # nobody can sign in
    password_hash = hash_password(settings.demo_password.get_secret_value())
    users = read_clinic_file(settings.clinic_data_file).users
    return InMemoryCredentialStore({user.id: password_hash for user in users})


@asynccontextmanager
async def open_storage(settings: Settings) -> AsyncIterator[Storage]:
    if settings.jwt_secret is None:
        raise RuntimeError("MEDIASSIST_JWT_SECRET is not set. Start with ./scripts/run.sh")
    tokens = TokenService(
        settings.jwt_secret.get_secret_value(), timedelta(minutes=settings.token_minutes)
    )

    def storage(
        clinic: ClinicRepository, memory: ConversationMemory, credentials: CredentialStore
    ) -> Storage:
        return Storage(clinic, memory, IdentityService(clinic, credentials, tokens))

    if settings.storage == "memory":
        if settings.environment not in ("development", "test"):
            raise RuntimeError("Memory storage holds invented data, so it is for development only.")
        yield storage(
            JsonClinicRepository(settings.clinic_data_file),
            ConversationMemory(InMemoryConversationStore(), None, settings.memory_recent_turns),
            _demo_credentials(settings),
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
        yield storage(
            MongoClinicRepository(database),
            ConversationMemory(store, cache, settings.memory_recent_turns),
            MongoCredentialStore(database["credentials"]),
        )
