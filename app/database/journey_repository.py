"""
Journey storage: one document per student in MongoDB `journeys` (_id = student_key).

Writes are compare-and-set on `revision`: `save` only succeeds if the stored revision equals the
journey's revision, then bumps it. Callers hold the student lock, so a conflict means a bug or a
stale web client, never a lost update.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Protocol

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.schemas.journey import Journey, utcnow

logger = logging.getLogger(__name__)


class RevisionConflict(Exception):
    """The stored journey changed since it was read."""


class JourneyRepository(Protocol):
    async def get(self, student_key: str) -> Journey | None: ...

    async def save(self, journey: Journey) -> Journey: ...

    async def delete(self, student_key: str) -> bool: ...


def _to_doc(journey: Journey) -> dict:
    doc = journey.model_dump(mode="json")
    doc["_id"] = journey.student_key
    return doc


def _from_doc(doc: dict) -> Journey:
    doc = dict(doc)
    doc.pop("_id", None)
    return Journey.model_validate(doc)


class InMemoryJourneyRepository:
    """Keeps JSON so every `get` returns an independent copy, like reading a database."""

    def __init__(self) -> None:
        self._data: dict[str, str] = {}

    async def get(self, student_key: str) -> Journey | None:
        raw = self._data.get(student_key)
        return Journey.model_validate_json(raw) if raw else None

    async def save(self, journey: Journey) -> Journey:
        raw = self._data.get(journey.student_key)
        stored_rev = json.loads(raw)["revision"] if raw else 0
        if stored_rev != journey.revision:
            raise RevisionConflict(journey.student_key)
        journey.revision += 1
        journey.updated_at = utcnow()
        self._data[journey.student_key] = journey.model_dump_json()
        return journey

    async def delete(self, student_key: str) -> bool:
        return self._data.pop(student_key, None) is not None


class MongoJourneyRepository:
    def __init__(self, db: Any, collection: str) -> None:
        self._col = db[collection]

    async def ensure_indexes(self) -> None:
        await self._col.create_index("updated_at", name="journeys_updated_at")

    async def get(self, student_key: str) -> Journey | None:
        doc = await self._col.find_one({"_id": student_key})
        return _from_doc(doc) if doc else None

    async def save(self, journey: Journey) -> Journey:
        expected = journey.revision
        journey.revision = expected + 1
        journey.updated_at = utcnow()
        doc = _to_doc(journey)
        try:
            if expected == 0:
                try:
                    await self._col.insert_one(doc)
                except DuplicateKeyError as e:
                    raise RevisionConflict(journey.student_key) from e
            else:
                found = await self._col.find_one_and_replace(
                    {"_id": journey.student_key, "revision": expected},
                    doc,
                    return_document=ReturnDocument.AFTER,
                )
                if found is None:
                    raise RevisionConflict(journey.student_key)
        except Exception:
            journey.revision = expected
            raise
        return journey

    async def delete(self, student_key: str) -> bool:
        res = await self._col.delete_one({"_id": student_key})
        return res.deleted_count > 0
