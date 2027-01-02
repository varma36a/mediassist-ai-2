"""Copy the synthetic data into MongoDB: uv run python -m app.clinic.seed"""

import asyncio

from pymongo import AsyncMongoClient

from app.clinic.mongo import MongoClinicRepository
from app.clinic.repository import read_clinic_file
from app.core.config import get_settings


async def main() -> None:
    settings = get_settings()
    if settings.environment not in ("development", "test"):
        raise SystemExit("Synthetic data is only for development and test.")
    data = read_clinic_file(settings.clinic_data_file)
    async with AsyncMongoClient(settings.mongo_url, serverSelectionTimeoutMS=5000) as client:
        repository = MongoClinicRepository(client[settings.mongo_database])
        await repository.save_all(data.users, data.patients)
    print(f"Saved {len(data.users)} users and {len(data.patients)} synthetic patients.")


if __name__ == "__main__":
    asyncio.run(main())
