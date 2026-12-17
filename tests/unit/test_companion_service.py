"""Companion turn orchestration with a scripted streamer (no LLM)."""

import asyncio
from contextlib import aclosing

import pytest

from app.services.companion import tools as T
from app.services.companion.briefing import WELCOME
from app.services.companion.companion_service import CompanionService, EmptyReplyError, TurnRequest
from app.services.llm.agents_runtime import ToolCalled
from tests.unit.companion_fakes import TEST_JSON, Collector, FakeStreamer, at, stores

WELCOME_ITEM = {"role": "assistant", "content": WELCOME}


def service(script=None, delay=0.0):
    journeys, messages, lock = stores()
    bg = Collector()
    streamer = FakeStreamer(script, delay)
    svc = CompanionService(journeys, messages, lock, recorder=None, streamer=streamer, model="gpt-4o-mini",
                           background=bg)
    return svc, streamer, bg


def req(text="Em chào anh", now=None, chat=1, **kw):
    return TurnRequest(student_key="user-1", chat_session_id=chat, text=text, now=now or at(), **kw)


@pytest.mark.asyncio
async def test_first_turn_starts_after_the_fixed_welcome_and_saves():
    svc, streamer, _ = service()
    out = await svc.turn(req(test_json=TEST_JSON, profile_json={"career_context": {}}))
    assert out.reply == "Chào bạn." and (out.session_no, out.turn, out.step, out.guard) == (1, 1, 0, "binh_thuong")
    j = await svc.journeys.get("user-1")
    assert j.revision == 1 and j.test_json == TEST_JSON and j.current_session.turns == 1
    msgs = await svc.messages.list_session("user-1", 1)
    assert [(m.role, m.content) for m in msgs] == [("student", "Em chào anh"), ("agent", "Chào bạn.")]
    assert streamer.calls[0] == [WELCOME_ITEM, {"role": "user", "content": "Em chào anh"}]


@pytest.mark.asyncio
async def test_history_within_a_session_and_fresh_start_on_a_new_day():
    seen = []

    def script(ctx, items):
        seen.append(ctx.transition.reason if ctx.transition else None)
        return ["Chào ", "bạn."]

    svc, streamer, _ = service(script)
    await svc.turn(req("một", now=at()))
    await svc.turn(req("hai", now=at(minutes=5)))
    assert [i["content"] for i in streamer.calls[1]] == [WELCOME, "một", "Chào bạn.", "hai"]
    out = await svc.turn(req("ba", now=at(days=2)))
    assert out.session_no == 2 and out.turn == 1 and "buổi mới 2 (new_day)" in out.events
    assert streamer.calls[2] == [{"role": "user", "content": "ba"}]
    assert seen == ["first", None, "new_day"]
    j = await svc.journeys.get("user-1")
    assert j.sessions[0].ended_at is not None and j.sessions[0].summary


@pytest.mark.asyncio
async def test_tool_mutations_are_persisted_and_recorder_fired():
    def script(ctx, items):
        T._chuyen_buoc(ctx, 1)
        T._record_appointment(ctx, "hỏi mẹ")
        return [ToolCalled("chuyen_buoc", '{"den_buoc":1}'), "Bắt ", "đầu nhé."]

    svc, _, bg = service(script)
    svc.recorder = type("R", (), {"after_turn": staticmethod(lambda rec: asyncio.sleep(0, result=rec))})()
    out = await svc.turn(req())
    assert out.tools == ['chuyen_buoc({"den_buoc":1})'] and out.step == 1
    j = await svc.journeys.get("user-1")
    assert j.current_step == 1 and j.appointments[0].text == "hỏi mẹ"
    assert (await svc.messages.list_session("user-1", 1))[1].tools == ["chuyen_buoc"]
    (rec,) = await bg.run_all()
    assert (rec.session_no, rec.turn, rec.reply, rec.previous_reply, rec.sensitive) == (1, 1, "Bắt đầu nhé.", WELCOME,
                                                                                       False)


@pytest.mark.asyncio
async def test_web_updates_are_marked_seen_after_a_reply():
    svc, _, _ = service()
    await svc.turn(req("một"))
    j = await svc.journeys.get("user-1")
    j.note_web_update("schools")
    await svc.journeys.save(j)
    await svc.turn(req("hai", now=at(minutes=1)))
    j = await svc.journeys.get("user-1")
    assert j.cap_nhat_web[0].seen and j.unseen_web_updates() == []


@pytest.mark.asyncio
async def test_cancelled_turn_saves_nothing_and_releases_lock():
    def script(ctx, items):
        T._record_appointment(ctx, "không được lưu")
        return ["a", "b", "c", "d"]

    svc, streamer, _ = service(script, delay=0.05)
    got = []

    async def consume():
        async with aclosing(svc.stream_turn(req())) as s:
            async for d in s:
                got.append(d)

    task = asyncio.create_task(consume())
    await asyncio.sleep(0.08)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert got and streamer.closed
    assert await svc.journeys.get("user-1") is None and await svc.messages.list_recent("user-1") == []
    async with svc.lock.hold("user-1", wait_s=0.1):  # released
        pass


@pytest.mark.asyncio
async def test_empty_reply_raises_and_saves_nothing():
    svc, _, _ = service(lambda ctx, items: ["  "])
    with pytest.raises(EmptyReplyError):
        await svc.turn(req())
    assert await svc.journeys.get("user-1") is None
