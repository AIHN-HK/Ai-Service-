"""Shared helpers for live tests (real OpenAI calls, costs money): run only with RUN_LIVE=1, one file at a time."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import pytest

from app.core.config import settings
from app.database.journey_repository import InMemoryJourneyRepository
from app.database.message_repository import InMemoryMessageRepository
from app.schemas.journey import Journey, SlotItem
from app.services.companion.companion_service import CompanionService, TurnOutcome, TurnRequest
from app.services.companion.guard import Guard
from app.services.knowledge.search import QdrantKnowledgeBase, TavilyWebSearch
from app.services.companion.recorder import Recorder
from app.utils.student_lock import LocalStudentLock

live = pytest.mark.skipif(
    os.getenv("RUN_LIVE") != "1" or not settings.OPENAI_API_KEY, reason="set RUN_LIVE=1 to call OpenAI"
)

# Backend shape, 36 questions (0-6 per group)
TEST_JSON = {
    "ranked": [{"type": "C", "score": 6}, {"type": "S", "score": 5}, {"type": "E", "score": 5},
               {"type": "A", "score": 3}, {"type": "I", "score": 2}, {"type": "R", "score": 1}],
    "scores": {"R": 1, "I": 2, "A": 3, "S": 5, "E": 5, "C": 6},
    "top3": ["C", "S", "E"],
    "top_code": "CSE",
}
T0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


class RecordingKB:
    """Wraps the real knowledge base to keep (query, [(score, title)]) of every call."""

    def __init__(self, inner: QdrantKnowledgeBase) -> None:
        self.inner, self.calls = inner, []

    async def search(self, query: str, limit: int):
        hits = await self.inner.search(query, limit)
        self.calls.append((query, [(round(h.score or 0, 2), h.title) for h in hits]))
        return hits


class Inline:
    """Background scheduler that keeps recorder jobs so the test can await them in order."""

    def __init__(self) -> None:
        self.jobs = []

    def __call__(self, coro, name):
        self.jobs.append(coro)

    async def drain(self):
        out = [await c for c in self.jobs]
        self.jobs.clear()
        return out


def build(recorder: bool = True) -> tuple[CompanionService, Inline]:
    journeys, messages, lock = InMemoryJourneyRepository(), InMemoryMessageRepository(), LocalStudentLock(30)
    bg = Inline()
    rec = Recorder(journeys, messages, lock) if recorder else None
    return CompanionService(journeys, messages, lock, recorder=rec, background=bg, guard=Guard(),
                            kb=QdrantKnowledgeBase(), web=TavilyWebSearch()), bg


async def chat(svc: CompanionService, bg: Inline, key: str, lines: list[str], start: datetime = T0,
               chat_session_id: int = 1, step: timedelta = timedelta(minutes=2),
               test_json: dict | None = TEST_JSON) -> list[TurnOutcome]:
    log, now = [], start
    for text in lines:
        out = await svc.turn(TurnRequest(student_key=key, chat_session_id=chat_session_id, text=text, now=now,
                                         test_json=test_json))
        await bg.drain()
        show(out)
        log.append(out)
        now += step
    return log


def show(o: TurnOutcome) -> None:
    t = f"{o.first_token_s:.1f}s" if o.first_token_s is not None else "-"
    print(f"\n-- buổi {o.session_no} lượt {o.turn} | bước {o.step} | guard {o.guard} | token đầu {t}, tổng {o.total_s:.1f}s")
    print(f"HS: {o.student_text}")
    for e in o.events:
        print(f"   ! {e}")
    for x in o.tools:
        print(f"   tool: {x[:160]}")
    print(f"AI: {o.reply}")


def show_profile(j: Journey) -> None:
    print(f"\nbước hiện tại: {j.current_step}")
    for key, items in j.slots.items():
        for i in items:
            print(f"+ [{key}] {i.text}  « {i.quote} »")
    for c in j.basket:
        print(f"* rổ: {c.name} | lý do: {c.ly_do_chon} | biểu mẫu: {c.bieu_mau}")
    print("việc hẹn:", [(a.id, a.text, a.by, a.done) for a in j.appointments])
    print("cờ an toàn:", [(e.session_no, e.turn, e.label) for e in j.safety_events])


def understood_journey(key: str, step: int = 1) -> Journey:
    """Journey at step `step` where step 1 is already well filled (anonymized persona from a real session)."""
    j = Journey(student_key=key, test_json=TEST_JSON, current_step=step)
    slots = {
        "so_thich": ["phân loại đồ trước rồi mới xếp gọn phòng, xong thấy vui", "thích Sử, Địa",
                     "giảng bài Lý cho bạn"],
        "kha_nang": ["viết sổ đầu bài của lớp từ lớp 9, cô giao vì cẩn thận",
                     "làm nhóm trưởng, chia việc rõ, từng thuyết phục cả nhóm đổi ý", "Tiếng Anh 9,8"],
        "tinh_cach": ["cầu toàn, thích mọi thứ theo kế hoạch"],
        "han_che": ["khó chịu khi kế hoạch đã chuẩn bị bị đổi"],
        "hoc_tap": ["mạnh Sử, Địa, Tiếng Anh; học lực giỏi; dự định khối D"],
        "uoc_mo": ["công việc ổn định, được tôn trọng"],
        "holland_phan_hoi": ["thấy giống Nghiệp vụ nhất vì thích sắp xếp, ít giống Quản lý"],
    }
    n = 0
    for key, texts in slots.items():
        for t in texts:
            n += 1
            j.slots.setdefault(key, []).append(SlotItem(id=n, text=t, quote=t, session_no=1, turn=n))
    return j
