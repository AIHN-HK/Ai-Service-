"""Shared fakes and sample data for companion unit tests (no LLM, no Redis, no Mongo)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from datetime import datetime, timedelta, timezone
from typing import Any

from app.database.journey_repository import InMemoryJourneyRepository
from app.database.message_repository import InMemoryMessageRepository
from app.schemas.journey import (BasketCareer, Decision, ExperienceEntry, Journey, SchoolEntry, SlotItem, SmartPlan,
                                 SmartRow)
from app.services.companion import ho_so
from app.services.companion.tools import TurnContext
from app.services.llm.agents_runtime import TextDelta, ToolCalled
from app.utils.student_lock import LocalStudentLock

T0 = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)

# Same shape as Backend ResultService.getResultRanking (36 questions, 0-6 per group)
TEST_JSON = {
    "ranked": [{"type": "S", "score": 5}, {"type": "A", "score": 4}, {"type": "E", "score": 4},
               {"type": "I", "score": 3}, {"type": "C", "score": 2}, {"type": "R", "score": 1}],
    "scores": {"R": 1, "I": 3, "A": 4, "S": 5, "E": 4, "C": 2},
    "top3": ["S", "A", "E"],
    "top_code": "SAE",
}


def at(minutes: float = 0, hours: float = 0, days: float = 0) -> datetime:
    return T0 + timedelta(minutes=minutes, hours=hours, days=days)


def journey(**kw: Any) -> Journey:
    kw.setdefault("student_key", "user-1")
    return Journey(**kw)


def add_slot(j: Journey, key: str, *texts: str, edited: bool = False) -> None:
    """Append items to a step-1 slot (as if the recorder wrote them, or the student when edited)."""
    items = j.slots.setdefault(key, [])
    for t in texts:
        items.append(SlotItem(id=j.next_slot_id(), text=t, quote=None if edited else t,
                              source="student" if edited else "chat", edited=edited, session_no=1, turn=1))


def fill_step(j: Journey, step: int) -> None:
    """Make step `step` (1-5) solid with minimal data (steps before it are not touched)."""
    if step == 1:
        for key, d in ho_so.slots().items():
            if d.bat_buoc:
                add_slot(j, key, *[f"{d.label} {i}" for i in range(max(1, d.toi_thieu))])
    elif step == 2:
        form = {k: f"{k} ..." for k in list(ho_so.career_form())[:6]}
        form.update(loi_the_voi_toi="kiên nhẫn", kho_khan_voi_toi="ngại nói trước đông người")
        j.basket = [BasketCareer(name=n, ly_do_chon="thích", bieu_mau=dict(form)) for n in ("Giáo viên", "Kế toán")]
    elif step == 3:
        j.schools.entries = [SchoolEntry(career=b.name, school_name="ĐH X", cutoff_scores="25, 26, 27")
                             for b in j.basket]
    elif step == 4:
        j.experience.entries = [ExperienceEntry(career="Giáo viên", tasks_done="dạy em", fit_score=8)]
        j.quyet_dinh = Decision(nghe="Giáo viên", truong="ĐHSP")
    elif step == 5:
        row = dict(cu_the="Ôn Toán", ket_qua="8.5 điểm", cach_thuc="mỗi tối 1 giờ", nguon_luc=["ca_nhan"],
                   thoi_gian="9/2026-5/2027")
        j.plan = SmartPlan(uoc_mo="có nghề ổn định", muc_tieu_ngan_han="đỗ ĐHSP", muc_tieu_dai_han="làm giáo viên",
                           cam_ket="Tôi sẽ trở thành sinh viên ngành Sư phạm Toán",
                           rows=[SmartRow(nhom=g, **row) for g in ("hoc_tap", "ky_nang_mem", "hoc_tap", "trai_nghiem",
                                                                  "khac")])


def ctx_for(j: Journey, turn: int = 1, messages: InMemoryMessageRepository | None = None) -> TurnContext:
    if not j.sessions:
        from app.services.companion.session import detect_session
        detect_session(j, 1, T0, timedelta(hours=3))
    return TurnContext(journey=j, turn=turn, messages=messages or InMemoryMessageRepository())


Script = Callable[[TurnContext, list[dict]], list[Any]]


class FakeStreamer:
    """Plays a script instead of the LLM. The script gets the turn context (it may call tool functions to
    mutate the journey, like the real agent) and the input items; it returns strings and ToolCalled events."""

    def __init__(self, script: Script | None = None, delay: float = 0.0) -> None:
        self.script = script or (lambda ctx, items: ["Chào ", "bạn."])
        self.delay = delay
        self.calls: list[list[dict]] = []
        self.closed = False

    async def stream(self, agent: Any, items: list[dict], context: TurnContext, max_turns: int) -> AsyncIterator:
        self.calls.append(items)
        try:
            for ev in self.script(context, items):
                if self.delay:
                    await asyncio.sleep(self.delay)
                yield TextDelta(ev) if isinstance(ev, str) else ev
        finally:
            self.closed = True


class FakeRunner:
    """Structured runner for the recorder: returns queued outputs per agent name."""

    def __init__(self, outputs: dict[str, list[Any]]) -> None:
        self.outputs = {k: list(v) for k, v in outputs.items()}
        self.prompts: dict[str, list[str]] = {}

    async def run(self, agent: Any, prompt: str) -> Any:
        self.prompts.setdefault(agent.name, []).append(prompt)
        return self.outputs[agent.name].pop(0)


class Collector:
    """Background scheduler that keeps coroutines so tests can await them."""

    def __init__(self) -> None:
        self.jobs: list[tuple[str, Any]] = []

    def __call__(self, coro: Any, name: str) -> None:
        self.jobs.append((name, coro))

    async def run_all(self) -> list[Any]:
        out = [await c for _, c in self.jobs]
        self.jobs.clear()
        return out


def stores() -> tuple[InMemoryJourneyRepository, InMemoryMessageRepository, LocalStudentLock]:
    return InMemoryJourneyRepository(), InMemoryMessageRepository(), LocalStudentLock(wait_s=1)


__all__ = ["T0", "TEST_JSON", "at", "journey", "add_slot", "fill_step", "ctx_for", "FakeStreamer", "FakeRunner", "Collector", "stores",
           "ToolCalled"]
