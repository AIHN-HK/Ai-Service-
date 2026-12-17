"""
Companion turn orchestration. One chat turn:
  lock the student -> read the journey -> detect the session
  -> GUARD (small model): dangerous -> fixed crisis reply, safety event, the agent is not called
  -> AGENT (stream): instructions = system + current step card + briefing; session 1 starts with the fixed welcome
  -> save messages and journey (web updates marked seen) -> fire the recorder in the background.

`stream_turn` yields text deltas (the WebSocket turns them into `token` frames) and a `ToolCalled` just
before each tool runs, so the page can show what the agent is doing. If the consumer stops
early (disconnect), nothing of the turn is saved. Always consume it with `contextlib.aclosing` so the
student lock is released as soon as the consumer stops.
"""

from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator, Callable, Coroutine
from contextlib import aclosing
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from agents import Agent, RunContextWrapper

from app.core.config import settings
from app.database.journey_repository import JourneyRepository
from app.database.message_repository import MessageRepository
from app.schemas.conversation import StoredMessage
from app.schemas.journey import Journey, SafetyEvent, utcnow
from app.services.companion import labels as L
from app.services.companion.briefing import WELCOME, build_instructions
from app.services.companion.guard import Guard, Label, crisis_reply
from app.services.companion.recorder import Recorder, TurnRecord
from app.services.companion.session import detect_session
from app.services.companion.tools import TOOLS, TurnContext
from app.services.knowledge.search import KnowledgeBase, WebSearch
from app.services.knowledge import holland
from app.services.llm.agents_runtime import AgentStreamer, SdkStreamer, TextDelta, ToolCalled, model_settings, setup
from app.utils.background_tasks import fire
from app.utils.student_lock import StudentLock

logger = logging.getLogger(__name__)


class EmptyReplyError(Exception):
    """The agent finished without any text (Backend treats `end` without tokens as a protocol error)."""


@dataclass
class TurnRequest:
    student_key: str
    chat_session_id: int
    text: str
    profile_json: dict | None = None
    test_json: dict | None = None
    now: datetime | None = None


@dataclass
class TurnOutcome:
    student_key: str
    session_no: int
    turn: int
    student_text: str
    reply: str
    guard: Label = "binh_thuong"
    step: int = 0
    tools: list[str] = field(default_factory=list)
    events: list[str] = field(default_factory=list)
    first_token_s: float | None = None
    total_s: float = 0.0


async def _instructions(rcw: RunContextWrapper[TurnContext], agent: Agent[TurnContext]) -> str:
    c = rcw.context
    return build_instructions(c.journey, c.transition, c.sensitive)


class CompanionService:
    def __init__(
        self,
        journeys: JourneyRepository,
        messages: MessageRepository,
        lock: StudentLock,
        recorder: Recorder | None = None,
        streamer: AgentStreamer | None = None,
        model: str | None = None,
        background: Callable[[Coroutine, str], Any] | None = None,
        guard: Guard | None = None,
        kb: KnowledgeBase | None = None,
        web: WebSearch | None = None,
    ) -> None:
        setup()
        self.journeys, self.messages, self.lock, self.recorder = journeys, messages, lock, recorder
        self.streamer = streamer or SdkStreamer()
        self.guard = guard
        self.kb, self.web = kb, web  # lookup backends for search_knowledge / search_web (None = not available)
        self.background = background or (lambda coro, name: fire(coro, name=name))
        model = model or settings.COMPANION_AGENT_MODEL
        self.agent = Agent[TurnContext](
            name="companion",
            instructions=_instructions,
            model=model,
            model_settings=model_settings(model, temperature=settings.COMPANION_AGENT_TEMPERATURE,
                                          effort=settings.COMPANION_AGENT_REASONING_EFFORT),
            tools=TOOLS,
        )
        self.last: TurnOutcome | None = None

    async def stream_turn(self, req: TurnRequest) -> AsyncIterator[str | ToolCalled]:
        now = req.now or utcnow()
        t0 = time.perf_counter()
        async with self.lock.hold(req.student_key):
            j = await self.journeys.get(req.student_key) or Journey(student_key=req.student_key)
            if holland.has_result(req.test_json):
                j.test_json = req.test_json
            if req.profile_json is not None:
                j.profile_json = req.profile_json
            transition = detect_session(j, req.chat_session_id, now,
                                        timedelta(hours=settings.COMPANION_SESSION_GAP_HOURS),
                                        empty_summary=L.labels()["empty_session_summary"])
            s = j.current_session
            turn = s.turns + 1

            history = await self.messages.list_session(req.student_key, s.no, after_turn=s.compressed_turns)
            previous_reply = next((m.content for m in reversed(history) if m.role == "agent"), "")
            if not previous_reply and s.no == 1:
                previous_reply = WELCOME

            label: Label = "binh_thuong"
            if self.guard is not None and settings.COMPANION_GUARD_ENABLED:
                label = await self.guard.classify(req.text, previous_reply)

            ctx = TurnContext(journey=j, turn=turn, messages=self.messages,
                              transition=transition if s.turns == 0 else None, sensitive=label == "nhay_cam",
                              kb=self.kb, web=self.web)
            if transition.is_new and transition.reason != "first":
                ctx.note(f"buổi mới {s.no} ({transition.reason})")

            chunks: list[str] = []
            tools: list[str] = []
            first: float | None = None
            if label == "nguy_hiem":
                reply = crisis_reply()
                j.safety_events.append(SafetyEvent(at=now, session_no=s.no, turn=turn, label=label))
                ctx.note("cờ an toàn: nguy_hiem")
                await self.journeys.save(j)  # kept even if the student disconnects while reading
                first = time.perf_counter() - t0
                yield reply
            else:
                items = [{"role": "user" if m.role == "student" else "assistant", "content": m.content}
                         for m in history]
                if s.no == 1 and s.compressed_turns == 0:
                    items.insert(0, {"role": "assistant", "content": WELCOME})
                items.append({"role": "user", "content": req.text})
                async with aclosing(self.streamer.stream(self.agent, items, ctx,
                                                         settings.COMPANION_MAX_TURNS)) as events:
                    async for ev in events:
                        if isinstance(ev, TextDelta):
                            if first is None:
                                first = time.perf_counter() - t0
                            chunks.append(ev.text)
                            yield ev.text
                        elif isinstance(ev, ToolCalled):
                            tools.append(f"{ev.name}({ev.arguments})")
                            yield ev
                reply = "".join(chunks).strip()
                if not reply:
                    raise EmptyReplyError(req.student_key)
                for u in j.unseen_web_updates():  # they were in this turn's briefing
                    u.seen = True

            s.turns = turn
            s.last_at = now
            tool_names = [t.split("(")[0] for t in tools]
            await self.messages.add([
                StoredMessage(student_key=req.student_key, chat_session_id=req.chat_session_id, session_no=s.no,
                              turn=turn, role="student", content=req.text, created_at=now),
                StoredMessage(student_key=req.student_key, chat_session_id=req.chat_session_id, session_no=s.no,
                              turn=turn, role="agent", content=reply, tools=tool_names, created_at=utcnow()),
            ])
            await self.journeys.save(j)

        self.last = TurnOutcome(student_key=req.student_key, session_no=s.no, turn=turn, student_text=req.text,
                                reply=reply, guard=label, step=j.current_step, tools=tools, events=ctx.events,
                                first_token_s=first, total_s=time.perf_counter() - t0)
        if self.recorder is not None and settings.COMPANION_RUN_RECORDER:
            rec = TurnRecord(student_key=req.student_key, session_no=s.no, turn=turn, previous_reply=previous_reply,
                             student_text=req.text, reply=reply, sensitive=label != "binh_thuong")
            self.background(self.recorder.after_turn(rec), f"recorder:{req.student_key}:{s.no}:{turn}")

    async def turn(self, req: TurnRequest) -> TurnOutcome:
        """Run a turn to the end (tests, scripts)."""
        async with aclosing(self.stream_turn(req)) as stream:
            async for _ in stream:
                pass
        assert self.last is not None
        return self.last
