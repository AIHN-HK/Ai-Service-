"""Safety guard: labels, fallbacks, and what a turn does with each label (no LLM)."""

import asyncio

import pytest

from app.services.companion.companion_service import CompanionService, TurnRequest
from app.services.companion.guard import Guard, GuardOut, crisis_reply
from tests.unit.companion_fakes import Collector, FakeRunner, FakeStreamer, at, stores


def guard_with(*labels, timeout_s=1.0):
    runner = FakeRunner({"guard": [GuardOut(label=x, ly_do="...") for x in labels]})
    return Guard(runner=runner, model="gpt-4o-mini", timeout_s=timeout_s), runner


class Recorded:
    def __init__(self):
        self.records = []

    async def after_turn(self, rec):
        self.records.append(rec)


def service(guard, script=None):
    journeys, messages, lock = stores()
    streamer, bg = FakeStreamer(script), Collector()
    svc = CompanionService(journeys, messages, lock, recorder=Recorded(), streamer=streamer, model="gpt-4o-mini",
                           background=bg, guard=guard)
    return svc, streamer, bg


@pytest.mark.asyncio
async def test_classify_returns_the_label_and_sees_context():
    g, runner = guard_with("nhay_cam")
    assert await g.classify("Em bị cô mắng, chán quá", previous_reply="Hôm nay thế nào?") == "nhay_cam"
    prompt = runner.prompts["guard"][0]
    assert "Chatbot (trước đó): Hôm nay thế nào?" in prompt and "HỌC SINH: Em bị cô mắng" in prompt


@pytest.mark.asyncio
async def test_guard_failure_or_timeout_lets_the_turn_through():
    class Broken:
        async def run(self, agent, prompt):
            raise RuntimeError("down")

    class Slow:
        async def run(self, agent, prompt):
            await asyncio.sleep(1)

    assert await Guard(runner=Broken(), model="gpt-4o-mini").classify("x") == "binh_thuong"
    assert await Guard(runner=Slow(), model="gpt-4o-mini", timeout_s=0.01).classify("x") == "binh_thuong"


def test_crisis_reply_gives_hotlines():
    text = crisis_reply()
    assert "111" in text and "115" in text and "người lớn" in text


@pytest.mark.asyncio
async def test_dangerous_turn_skips_the_agent_and_flags_safety():
    g, _ = guard_with("nguy_hiem")
    svc, streamer, bg = service(g)
    out = await svc.turn(TurnRequest(student_key="user-1", chat_session_id=1, text="em không muốn sống nữa", now=at()))
    assert out.reply == crisis_reply() and out.guard == "nguy_hiem" and streamer.calls == []
    j = await svc.journeys.get("user-1")
    (ev,) = j.safety_events
    assert (ev.session_no, ev.turn, ev.label) == (1, 1, "nguy_hiem") and not hasattr(ev, "text")
    msgs = await svc.messages.list_session("user-1", 1)
    assert [m.content for m in msgs] == ["em không muốn sống nữa", crisis_reply()]
    await bg.run_all()
    assert svc.recorder.records[0].sensitive


@pytest.mark.asyncio
async def test_sensitive_turn_reaches_the_agent_flagged():
    seen = {}

    def script(ctx, items):
        seen["sensitive"] = ctx.sensitive
        return ["Mình nghe đây."]

    g, _ = guard_with("nhay_cam", "binh_thuong")
    svc, _, bg = service(g, script)
    out = await svc.turn(TurnRequest(student_key="user-1", chat_session_id=1, text="em buồn quá", now=at()))
    assert seen["sensitive"] and out.guard == "nhay_cam" and out.reply == "Mình nghe đây."
    await svc.turn(TurnRequest(student_key="user-1", chat_session_id=1, text="em thích vẽ", now=at(minutes=1)))
    assert not seen["sensitive"]
    await bg.run_all()
    assert [r.sensitive for r in svc.recorder.records] == [True, False]
    assert (await svc.journeys.get("user-1")).safety_events == []


@pytest.mark.asyncio
async def test_guard_can_be_switched_off(monkeypatch):
    g, runner = guard_with()
    monkeypatch.setattr("app.services.companion.companion_service.settings.COMPANION_GUARD_ENABLED", False)
    svc, streamer, bg = service(g)
    await svc.turn(TurnRequest(student_key="user-1", chat_session_id=1, text="chào", now=at()))
    await bg.run_all()
    assert runner.prompts == {} and len(streamer.calls) == 1
