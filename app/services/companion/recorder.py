"""
Background work after each turn (never on the reply path): fill profile slots, catch appointments, keep the
rolling summary, compress long sessions.

The LLM proposes, code decides (`apply_slots`): a quote must really be in the student's message; no duplicates;
a slot the student edited on the web is never overwritten; only slots marked `ai_dien` in ho_so.yaml are written.
On a sensitive or dangerous turn only the rolling summary is updated.
LLM calls run without the student lock on a snapshot; results are applied under the lock to a freshly read
journey, so a web edit or the next turn is never overwritten.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Literal

from agents import Agent
from pydantic import BaseModel

from app.core.config import settings
from app.database.journey_repository import JourneyRepository
from app.database.message_repository import MessageRepository
from app.schemas.journey import Appointment, Journey, SlotItem
from app.services.companion import ho_so
from app.services.companion.briefing import profile_view
from app.services.companion.session import apply_compression, compression_range, needs_compression
from app.services.llm.agents_runtime import SdkRunner, StructuredRunner, model_settings
from app.utils.prompt_loader import render
from app.utils.student_lock import StudentLock
from app.utils.text import norm, overlap_score, quote_ok

logger = logging.getLogger(__name__)

SAME_APPOINTMENT = 0.6  # word overlap above which a recorder appointment repeats one already recorded
SAME_ITEM = 0.6  # word overlap above which `thay_cho` names an existing slot item

# ------------------------------------------------------------------ LLM output schema


class SlotUpdate(BaseModel):
    o: str
    thao_tac: Literal["them", "thay", "bo"]
    text: str
    quote: str
    nghe: str | None
    thay_cho: str | None  # "thay"/"bo": the old item's text, copied from the current profile


class SlotsOut(BaseModel):
    cap_nhat: list[SlotUpdate]
    viec_hen_moi: list[str]
    viec_hen_xong: list[int]
    tom_tat_cuon: str


@dataclass
class TurnRecord:
    student_key: str
    session_no: int
    turn: int
    previous_reply: str
    student_text: str
    reply: str
    sensitive: bool = False  # guard label nhay_cam or nguy_hiem: no slot is written


@dataclass
class RecorderResult:
    written: list[str] = field(default_factory=list)  # "so_thich: ..." / "[Nghề] loi_the_voi_toi: ..."
    removed: list[str] = field(default_factory=list)  # "so_thich: <old text>" taken out on the student's word
    dropped: list[tuple[SlotUpdate, str]] = field(default_factory=list)
    new_appointments: list[int] = field(default_factory=list)
    done_appointments: list[int] = field(default_factory=list)
    compressed: bool = False


# ------------------------------------------------------------------ prompt data


def basket_view(j: Journey) -> list[dict]:
    return [{"name": c.name, "ly_do_chon": c.ly_do_chon, "loi_the": c.bieu_mau.get("loi_the_voi_toi", ""),
             "kho_khan": c.bieu_mau.get("kho_khan_voi_toi", "")} for c in j.basket]


def slots_prompt(j: Journey, rec: TurnRecord) -> str:
    s = next((x for x in j.sessions if x.no == rec.session_no), None)
    return render("companion/recorder/slots_input.md", profile=profile_view(j), basket=basket_view(j),
                  appointments=j.open_appointments(), rolling_summary=s.rolling_summary if s else "",
                  session_no=rec.session_no, turn=rec.turn, sensitive=rec.sensitive,
                  previous_reply=rec.previous_reply, student_text=rec.student_text, reply=rec.reply)


def slots_instructions() -> str:
    slots = [{"key": d.key, "label": d.label, "mo_ta": d.mo_ta, "kieu": d.kieu}
             for d in ho_so.slots().values() if d.ai_dien]
    career = [{"key": k, "label": v["label"], "mo_ta": v["mo_ta"]} for k, v in ho_so.career_slots().items()]
    return render("companion/recorder/slots.md", slots=slots, career_slots=career)


# ------------------------------------------------------------------ apply (pure, unit-tested)


def _student_owned(i: SlotItem) -> bool:
    return i.edited or i.source == "student"


def _find_item(items: list[SlotItem], old: str | None) -> SlotItem | None:
    """The item `old` names: same text, else the best word overlap >= SAME_ITEM."""
    if not old or not old.strip():
        return None
    for i in items:
        if norm(i.text) == norm(old):
            return i
    score, best = max(((overlap_score(old, i.text), i) for i in items), key=lambda x: x[0], default=(0.0, None))
    return best if score >= SAME_ITEM else None


def _write_slot(j: Journey, u: SlotUpdate, rec: TurnRecord, res: RecorderResult) -> str | None:
    """Write one step-1 slot update; returns why it was dropped, or None."""
    d = ho_so.slots().get(u.o)
    if d is None or not d.ai_dien:
        return "unknown slot"
    items = j.slots.setdefault(u.o, [])
    if u.thao_tac == "bo":
        old = _find_item(items, u.thay_cho) or (items[0] if d.kieu == "text" and items else None)
        if old is None:
            return "nothing to remove"
        if _student_owned(old):
            return "edited by the student"
        items.remove(old)
        res.removed.append(f"{u.o}: {old.text}")
        return None
    if any(norm(i.text) == norm(u.text) for i in items):
        return "duplicate"
    item = SlotItem(id=j.next_slot_id(), text=u.text.strip(), quote=u.quote.strip(), source="chat",
                    session_no=rec.session_no, turn=rec.turn)
    if d.kieu == "text":
        if any(_student_owned(i) for i in items):
            return "edited by the student"
        j.slots[u.o] = [item]
        return None
    old = _find_item(items, u.thay_cho) if u.thao_tac == "thay" else None
    if old is not None:
        if _student_owned(old):
            return "edited by the student"
        items[items.index(old)] = item
    else:
        items.append(item)
    return None


def _write_career(j: Journey, u: SlotUpdate) -> str | None:
    if u.o not in ho_so.career_slots():
        return "unknown slot"
    c = j.find_basket(u.nghe)
    if c is None:
        return "career not in the basket"
    if u.o in c.student_keys:
        return "edited by the student"
    text = u.text.strip()
    current = c.ly_do_chon if u.o == "ly_do_chon" else c.bieu_mau.get(u.o, "")
    if norm(text) in norm(current):
        return "duplicate"
    new = text if (u.thao_tac == "thay" or not current.strip()) else f"{current.rstrip('. ')}. {text}"
    if u.o == "ly_do_chon":
        c.ly_do_chon = new
    else:
        c.bieu_mau[u.o] = new
    return None


def apply_slots(j: Journey, out: SlotsOut, rec: TurnRecord, res: RecorderResult) -> None:
    """Merge the recorder output into the journey (see the module docstring for the rules)."""
    if not rec.sensitive:
        for u in out.cap_nhat:
            if not u.text.strip() and u.thao_tac != "bo":
                continue
            if not quote_ok(u.quote, [rec.student_text]):
                res.dropped.append((u, "quote not in the student's message"))
                continue
            if u.thao_tac == "bo" and u.nghe:
                res.dropped.append((u, "remove only applies to step-1 slots"))
                continue
            why = _write_career(j, u) if u.nghe else _write_slot(j, u, rec, res)
            if why:
                res.dropped.append((u, why))
            elif u.thao_tac != "bo":
                res.written.append(f"{'[' + u.nghe + '] ' if u.nghe else ''}{u.o}: {u.text.strip()}")
        for text in out.viec_hen_moi:
            text = text.strip()
            if not text or any(overlap_score(text, a.text) >= SAME_APPOINTMENT for a in j.open_appointments()):
                continue
            new_id = j.next_appointment_id()
            j.appointments.append(Appointment(id=new_id, text=text, session_no=rec.session_no, turn=rec.turn,
                                              by="recorder"))
            res.new_appointments.append(new_id)
        for aid in out.viec_hen_xong:
            for a in j.appointments:
                if a.id == aid and not a.done:
                    a.done, a.done_by = True, "chat"
                    res.done_appointments.append(aid)
    s = next((x for x in j.sessions if x.no == rec.session_no), None)
    if s is not None and s.ended_at is None and out.tom_tat_cuon.strip():
        s.rolling_summary = out.tom_tat_cuon.strip()


# ------------------------------------------------------------------ runner


class Recorder:
    def __init__(self, journeys: JourneyRepository, messages: MessageRepository, lock: StudentLock,
                 runner: StructuredRunner | None = None, model: str | None = None) -> None:
        self.journeys, self.messages, self.lock = journeys, messages, lock
        self.runner = runner or SdkRunner()
        model = model or settings.COMPANION_RECORDER_MODEL
        ms = model_settings(model, temperature=0)
        self.slots_agent = Agent(name="recorder_slots", instructions=slots_instructions(), model=model,
                                 model_settings=ms, output_type=SlotsOut)
        self.summary_agent = Agent(name="recorder_summary", instructions=render("companion/recorder/summary.md"),
                                   model=model, model_settings=ms)

    async def after_turn(self, rec: TurnRecord) -> RecorderResult:
        res = RecorderResult()
        snapshot = await self.journeys.get(rec.student_key)
        if snapshot is None:
            return res

        out: SlotsOut = await self.runner.run(self.slots_agent, slots_prompt(snapshot, rec))
        async with self.lock.hold(rec.student_key):
            j = await self.journeys.get(rec.student_key)
            apply_slots(j, out, rec, res)
            j = await self.journeys.save(j)

        s = next((x for x in j.sessions if x.no == rec.session_no), None)
        if s is not None and needs_compression(s, settings.COMPANION_COMPRESS_AFTER_TURNS):
            await self._compress(rec.student_key, s.no, s.head_summary,
                                 *compression_range(s, settings.COMPANION_KEEP_LAST_TURNS), res)
        logger.info("Recorder %s s%s t%s: +%d slots, -%d slots, %d dropped, +%d appointments, compressed=%s",
                    rec.student_key, rec.session_no, rec.turn, len(res.written), len(res.removed), len(res.dropped),
                    len(res.new_appointments), res.compressed)
        if res.removed:
            logger.info("Recorder %s removed: %s", rec.student_key, res.removed)
        return res

    async def _compress(self, key: str, session_no: int, previous: str, after: int, upto: int,
                        res: RecorderResult) -> None:
        msgs = await self.messages.list_session(key, session_no, after_turn=after, upto_turn=upto)
        if not msgs:
            return
        prompt = render("companion/recorder/summary_input.md", previous=previous,
                        messages=[{"role": m.role, "content": m.content} for m in msgs])
        summary = str(await self.runner.run(self.summary_agent, prompt)).strip()
        async with self.lock.hold(key):
            j = await self.journeys.get(key)
            s = next((x for x in j.sessions if x.no == session_no), None)
            if s is None or s.compressed_turns != after:  # compressed meanwhile
                return
            apply_compression(s, summary, upto)
            await self.journeys.save(j)
        res.compressed = True
