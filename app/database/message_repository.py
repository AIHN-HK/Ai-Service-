"""
Chat message storage: MongoDB `chat_messages`, one document per message.

Indexed by (student_key, created_at) for history pages and (student_key, session_no, turn) for the
agent's working window.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Protocol

from pymongo import ASCENDING, DESCENDING

from app.schemas.conversation import StoredMessage


class MessageRepository(Protocol):
    async def add(self, messages: list[StoredMessage]) -> None: ...

    async def list_session(self, student_key: str, session_no: int, after_turn: int = 0,
                           upto_turn: int | None = None) -> list[StoredMessage]: ...

    async def list_other_sessions(self, student_key: str, exclude_session_no: int,
                                  limit: int = 500) -> list[StoredMessage]: ...

    async def list_recent(self, student_key: str, limit: int = 50, before: datetime | None = None,
                          session_no: int | None = None) -> list[StoredMessage]: ...

    async def delete_student(self, student_key: str) -> int: ...


def _in_range(m: StoredMessage, after_turn: int, upto_turn: int | None) -> bool:
    return m.turn > after_turn and (upto_turn is None or m.turn <= upto_turn)


class InMemoryMessageRepository:
    def __init__(self) -> None:
        self._items: list[StoredMessage] = []

    async def add(self, messages: list[StoredMessage]) -> None:
        self._items.extend(m.model_copy() for m in messages)

    async def list_session(self, student_key: str, session_no: int, after_turn: int = 0,
                           upto_turn: int | None = None) -> list[StoredMessage]:
        return [m.model_copy() for m in self._items
                if m.student_key == student_key and m.session_no == session_no and _in_range(m, after_turn, upto_turn)]

    async def list_other_sessions(self, student_key: str, exclude_session_no: int,
                                  limit: int = 500) -> list[StoredMessage]:
        found = [m for m in self._items if m.student_key == student_key and m.session_no != exclude_session_no]
        return [m.model_copy() for m in found[-limit:]]

    async def list_recent(self, student_key: str, limit: int = 50, before: datetime | None = None,
                          session_no: int | None = None) -> list[StoredMessage]:
        found = [m for m in self._items if m.student_key == student_key
                 and (before is None or m.created_at < before)
                 and (session_no is None or m.session_no == session_no)]
        return [m.model_copy() for m in found[-limit:]]

    async def delete_student(self, student_key: str) -> int:
        before = len(self._items)
        self._items = [m for m in self._items if m.student_key != student_key]
        return before - len(self._items)


class MongoMessageRepository:
    def __init__(self, db: Any, collection: str) -> None:
        self._col = db[collection]

    async def ensure_indexes(self) -> None:
        await self._col.create_index([("student_key", ASCENDING), ("created_at", ASCENDING)],
                                     name="messages_student_time")
        await self._col.create_index([("student_key", ASCENDING), ("session_no", ASCENDING), ("turn", ASCENDING)],
                                     name="messages_student_session_turn")

    @staticmethod
    def _load(doc: dict) -> StoredMessage:
        doc.pop("_id", None)
        created = doc.get("created_at")
        if isinstance(created, datetime) and created.tzinfo is None:  # pymongo returns naive UTC
            doc["created_at"] = created.replace(tzinfo=timezone.utc)
        return StoredMessage.model_validate(doc)

    async def add(self, messages: list[StoredMessage]) -> None:
        if messages:
            await self._col.insert_many([m.model_dump() for m in messages], ordered=True)

    async def list_session(self, student_key: str, session_no: int, after_turn: int = 0,
                           upto_turn: int | None = None) -> list[StoredMessage]:
        turn: dict = {"$gt": after_turn}
        if upto_turn is not None:
            turn["$lte"] = upto_turn
        cursor = self._col.find({"student_key": student_key, "session_no": session_no, "turn": turn}).sort(
            [("turn", ASCENDING), ("created_at", ASCENDING)])
        return [self._load(d) async for d in cursor]

    async def list_other_sessions(self, student_key: str, exclude_session_no: int,
                                  limit: int = 500) -> list[StoredMessage]:
        cursor = self._col.find({"student_key": student_key, "session_no": {"$ne": exclude_session_no}}).sort(
            "created_at", DESCENDING).limit(limit)
        items = [self._load(d) async for d in cursor]
        return items[::-1]

    async def list_recent(self, student_key: str, limit: int = 50, before: datetime | None = None,
                          session_no: int | None = None) -> list[StoredMessage]:
        q: dict = {"student_key": student_key}
        if before is not None:
            q["created_at"] = {"$lt": before}
        if session_no is not None:
            q["session_no"] = session_no
        cursor = self._col.find(q).sort("created_at", DESCENDING).limit(limit)
        items = [self._load(d) async for d in cursor]
        return items[::-1]

    async def delete_student(self, student_key: str) -> int:
        res = await self._col.delete_many({"student_key": student_key})
        return res.deleted_count
