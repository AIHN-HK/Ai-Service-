"""Repositories: compare-and-set on revision (in-memory and Mongo logic with a fake collection), messages."""

import pytest
from pymongo.errors import DuplicateKeyError

from app.database.journey_repository import InMemoryJourneyRepository, MongoJourneyRepository, RevisionConflict
from app.database.message_repository import InMemoryMessageRepository
from app.schemas.conversation import StoredMessage
from tests.unit.companion_fakes import at, journey


class FakeCollection:
    def __init__(self):
        self.docs = {}

    async def insert_one(self, doc):
        if doc["_id"] in self.docs:
            raise DuplicateKeyError("dup")
        self.docs[doc["_id"]] = dict(doc)

    async def find_one(self, q):
        d = self.docs.get(q["_id"])
        return dict(d) if d else None

    async def find_one_and_replace(self, q, doc, return_document=None):
        d = self.docs.get(q["_id"])
        if d is None or d["revision"] != q["revision"]:
            return None
        self.docs[q["_id"]] = dict(doc)
        return dict(doc)


@pytest.mark.asyncio
async def test_in_memory_compare_and_set():
    repo = InMemoryJourneyRepository()
    a = await repo.save(journey())
    assert a.revision == 1
    stale = await repo.get("user-1")
    fresh = await repo.get("user-1")
    fresh.current_step = 1
    await repo.save(fresh)
    with pytest.raises(RevisionConflict):
        await repo.save(stale)
    assert (await repo.get("user-1")).revision == 2
    assert await repo.delete("user-1") and await repo.get("user-1") is None


@pytest.mark.asyncio
async def test_mongo_compare_and_set_with_fake_collection():
    col = FakeCollection()
    repo = MongoJourneyRepository({"journeys": col}, "journeys")
    j = await repo.save(journey())
    assert j.revision == 1 and col.docs["user-1"]["revision"] == 1
    with pytest.raises(RevisionConflict):
        await repo.save(journey())  # a second "new" journey for the same student
    stale = await repo.get("user-1")
    await repo.save(await repo.get("user-1"))
    with pytest.raises(RevisionConflict):
        await repo.save(stale)
    assert stale.revision == 1  # unchanged after a failed save


@pytest.mark.asyncio
async def test_messages_by_session_and_other_sessions():
    repo = InMemoryMessageRepository()
    msgs = [StoredMessage(student_key="user-1", chat_session_id=1, session_no=s, turn=t, role="student",
                          content=f"{s}-{t}", created_at=at(days=s, minutes=t)) for s in (1, 2) for t in (1, 2, 3)]
    await repo.add(msgs)
    assert [m.content for m in await repo.list_session("user-1", 2, after_turn=1)] == ["2-2", "2-3"]
    assert [m.content for m in await repo.list_session("user-1", 1, after_turn=0, upto_turn=2)] == ["1-1", "1-2"]
    assert {m.session_no for m in await repo.list_other_sessions("user-1", 2)} == {1}
    assert [m.content for m in await repo.list_recent("user-1", limit=2)] == ["2-2", "2-3"]
    assert await repo.delete_student("user-1") == 6
