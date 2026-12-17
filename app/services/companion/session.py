"""
Session (buổi) boundaries, detected when a message arrives: no timers, no "session ended" signal from Backend.

A new session opens when, since the last message:
- the calendar day changed in Vietnam time (`new_day`: the agent greets and recaps the progress), or
- another Backend chat session is used (`new_chat`), or
- >= gap passed on the same day (`returned`: a short greeting back).
The old session is closed with its rolling summary (already written by the recorder).
Long sessions: the beginning is compressed into a summary (recorder job); the agent only gets the rest verbatim.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from app.schemas.journey import Journey, SessionMeta
from app.utils.prompt_loader import render_phrase

Reason = Literal["first", "new_day", "returned", "new_chat", "continue"]

VN_TZ = timezone(timedelta(hours=7))  # Asia/Ho_Chi_Minh, no daylight saving


def vn_date(t: datetime) -> date:
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return t.astimezone(VN_TZ).date()


@dataclass
class SessionTransition:
    is_new: bool
    reason: Reason
    gap: timedelta | None = None
    previous: SessionMeta | None = None


def detect_session(journey: Journey, chat_session_id: int, now: datetime, gap: timedelta,
                   empty_summary: str = "") -> SessionTransition:
    """Call when a message arrives. Opens a new session if needed (mutates the journey) and says why."""
    cur = journey.current_session
    if cur is None:
        journey.sessions.append(SessionMeta(no=1, chat_session_id=chat_session_id, started_at=now, last_at=now))
        return SessionTransition(is_new=True, reason="first")
    since = now - cur.last_at
    if vn_date(now) != vn_date(cur.last_at):
        reason: Reason = "new_day"
    elif chat_session_id != cur.chat_session_id:
        reason = "new_chat"
    elif since >= gap:
        reason = "returned"
    else:
        return SessionTransition(is_new=False, reason="continue", gap=since)
    close_session(cur, empty_summary)
    journey.sessions.append(SessionMeta(no=cur.no + 1, chat_session_id=chat_session_id, started_at=now, last_at=now))
    return SessionTransition(is_new=True, reason=reason, gap=since, previous=cur)


def close_session(s: SessionMeta, empty_summary: str = "") -> None:
    """Close with data already there (no LLM call, does not slow the new turn)."""
    s.ended_at = s.last_at
    if s.summary is None:
        parts = [p for p in (s.head_summary, s.rolling_summary) if p]
        s.summary = " ".join(parts) or empty_summary or None


def describe_gap(td: timedelta) -> str:
    h = td.total_seconds() / 3600
    if h < 1:
        unit, n = "minutes", max(1, round(h * 60))
    elif h < 24:
        unit, n = "hours", round(h)
    elif (d := round(h / 24)) < 14:
        unit, n = "days", d
    else:
        unit, n = "weeks", round(d / 7)
    return render_phrase("companion/shared/labels.yaml", f"gap.{unit}", n=n)


def needs_compression(s: SessionMeta, compress_after: int) -> bool:
    return s.turns - s.compressed_turns > compress_after


def compression_range(s: SessionMeta, keep_last: int) -> tuple[int, int]:
    """(after_turn, upto_turn) of the part to compress: after what is already compressed, before the last turns."""
    return s.compressed_turns, s.turns - keep_last


def apply_compression(s: SessionMeta, summary: str, upto_turn: int) -> None:
    s.head_summary = summary
    s.compressed_turns = upto_turn
