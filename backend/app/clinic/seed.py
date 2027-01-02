"""Copy the synthetic data into MongoDB: uv run python -m app.clinic.seed"""

import asyncio

from pymongo import AsyncMongoClient

from app.clinic.mongo import MongoClinicRepository
from app.clinic.repository import read_clinic_file
from app.core.config import get_settings
from app.identity.passwords import hash_password
from app.identity.store import MongoCredentialStore


async def main() -> None:
    settings = get_settings()
    if settings.environment not in ("development", "test"):
        raise SystemExit("Synthetic data is only for development and test.")
    if settings.demo_password is None:
        raise SystemExit("MEDIASSIST_DEMO_PASSWORD is not set. Start with ./scripts/run.sh")
    password = settings.demo_password.get_secret_value()
    data = read_clinic_file(settings.clinic_data_file)
    async with AsyncMongoClient(settings.mongo_url, serverSelectionTimeoutMS=5000) as client:
        database = client[settings.mongo_database]
        repository = MongoClinicRepository(database)
        await repository.save_all(data.users, data.patients)
        credentials = MongoCredentialStore(database["credentials"])
        for user in data.users:
            await credentials.save(user.id, hash_password(password))
    print(f"Saved {len(data.users)} users and {len(data.patients)} synthetic patients.")


if __name__ == "__main__":
    asyncio.run(main())
