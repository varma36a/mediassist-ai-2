"""mongomock has no async version, so this adds `async` around the few calls we use."""

from typing import Any

import mongomock


class _Cursor:
    def __init__(self, cursor: Any) -> None:
        self._cursor = cursor

    def sort(self, *args: Any) -> "_Cursor":
        return _Cursor(self._cursor.sort(*args))

    def limit(self, count: int) -> "_Cursor":
        return _Cursor(self._cursor.limit(count))

    async def to_list(self) -> list[dict]:
        return list(self._cursor)


class _Collection:
    def __init__(self, collection: Any) -> None:
        self.sync = collection

    def find(self, query: dict) -> _Cursor:
        return _Cursor(self.sync.find(query))

    async def create_index(self, *args: Any, **kwargs: Any) -> str:
        return self.sync.create_index(*args, **kwargs)

    async def insert_one(self, document: dict) -> Any:
        return self.sync.insert_one(document)

    async def find_one(self, query: dict) -> dict | None:
        return self.sync.find_one(query)

    async def replace_one(self, query: dict, document: dict, upsert: bool) -> Any:
        return self.sync.replace_one(query, document, upsert=upsert)

    async def delete_many(self, query: dict) -> Any:
        return self.sync.delete_many(query)


class FakeDatabase:
    def __init__(self) -> None:
        self._database = mongomock.MongoClient(tz_aware=True)["test"]

    def __getitem__(self, name: str) -> _Collection:
        return _Collection(self._database[name])
