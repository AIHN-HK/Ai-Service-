"""
Journey reads and edits from the web (via Backend).

Editable by the student: step-1 slots (add, edit, delete), career basket, reason and 11-item form per career,
schools and experience forms, decision, SMART plan, appointment done flags. Not editable: current step (the chat
moves it with the student's agreement), quotes, session summaries, safety events.
Every edit names the revision it was based on; a stale revision is a conflict (the page must reload).
Edits take the student lock, so they never interleave with a chat turn or the recorder.
Saving a form records a `cap_nhat_web` entry: the next chat turn mentions it ("MỚI TRÊN WEB").
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from app.core.config import settings
from app.database.journey_repository import JourneyRepository, RevisionConflict
from app.database.message_repository import MessageRepository
from app.schemas.conversation import StoredMessage
from app.schemas.journey import (TEXT_MAX, BasketCareer, Decision, ExperienceForm, Journey, SchoolsForm, SessionMeta,
                                 SlotItem, SmartPlan, utcnow)
from app.services.companion import ho_so
from app.services.companion.briefing import WELCOME
from app.services.companion.progress import steps_view
from app.services.knowledge import career_map
from app.utils.student_lock import StudentLock


class JourneyNotFound(Exception):
    pass


class ItemNotFound(Exception):
    pass


class EditRejected(Exception):
    """The edit breaks a rule (e.g. basket full, unknown slot)."""


class JourneyService:
    def __init__(self, journeys: JourneyRepository, messages: MessageRepository, lock: StudentLock) -> None:
        self.journeys, self.messages, self.lock = journeys, messages, lock

    # ------------------------------------------------------------- read

    async def get(self, student_key: str) -> Journey:
        """The stored journey, or an empty one (revision 0) if the student has not chatted yet."""
        return await self.journeys.get(student_key) or Journey(student_key=student_key)

    @staticmethod
    def view(j: Journey) -> dict:
        """Journey for the page: the stored record plus the 5 steps, labels and the fixed welcome."""
        data = j.model_dump(mode="json", exclude={"log", "safety_events"})
        data["steps"] = steps_view(j)
        data["ho_so_labels"] = ho_so.labels()
        data["welcome"] = WELCOME if not j.sessions else None
        return data

    async def sessions(self, student_key: str) -> list[SessionMeta]:
        j = await self.journeys.get(student_key)
        return j.sessions if j else []

    async def messages_page(self, student_key: str, limit: int = 50, before: datetime | None = None,
                            session_no: int | None = None) -> list[StoredMessage]:
        return await self.messages.list_recent(student_key, limit=limit, before=before, session_no=session_no)

    # ------------------------------------------------------------- edit plumbing

    async def _edit(self, student_key: str, revision: int, change: Callable[[Journey], None]) -> Journey:
        async with self.lock.hold(student_key):
            j = await self.journeys.get(student_key) or Journey(student_key=student_key)
            if j.revision != revision:
                raise RevisionConflict(student_key)
            change(j)
            return await self.journeys.save(j)

    @staticmethod
    def _basket(j: Journey, name: str) -> BasketCareer:
        c = j.find_basket(name)
        if c is None:
            raise ItemNotFound(f"career '{name}'")
        return c

    # ------------------------------------------------------------- step 1: slots

    async def add_slot_item(self, student_key: str, revision: int, slot: str, text: str) -> Journey:
        d = ho_so.slots().get(slot)
        if d is None:
            raise EditRejected(f"unknown slot '{slot}'")

        def change(j: Journey) -> None:
            item = SlotItem(id=j.next_slot_id(), text=text.strip(), source="student", edited=True)
            if d.kieu == "text":
                j.slots[slot] = [item]
            else:
                j.slots.setdefault(slot, []).append(item)
            j.note_web_update("ho_so", d.label)
        return await self._edit(student_key, revision, change)

    async def update_slot_item(self, student_key: str, revision: int, slot: str, item_id: int, text: str) -> Journey:
        def change(j: Journey) -> None:
            item = next((i for i in j.slot(slot) if i.id == item_id), None)
            if item is None:
                raise ItemNotFound(f"slot item {slot}/{item_id}")
            item.text, item.edited = text.strip(), True
            d = ho_so.slots().get(slot)
            j.note_web_update("ho_so", d.label if d else slot)
        return await self._edit(student_key, revision, change)

    async def delete_slot_item(self, student_key: str, revision: int, slot: str, item_id: int) -> Journey:
        def change(j: Journey) -> None:
            items = j.slot(slot)
            kept = [i for i in items if i.id != item_id]
            if len(kept) == len(items):
                raise ItemNotFound(f"slot item {slot}/{item_id}")
            j.slots[slot] = kept
        return await self._edit(student_key, revision, change)

    # ------------------------------------------------------------- step 2: basket

    async def add_career(self, student_key: str, revision: int, name: str) -> Journey:
        def change(j: Journey) -> None:
            canonical = career_map.find_career(name)
            final = canonical or name.strip()
            if j.find_basket(final):
                raise EditRejected(f"'{final}' is already in the basket")
            if len(j.basket) >= settings.COMPANION_BASKET_MAX:
                raise EditRejected(f"the basket holds at most {settings.COMPANION_BASKET_MAX} careers")
            s = j.current_session
            j.basket.append(BasketCareer(name=final, on_map=canonical is not None, added_by="student",
                                         added_session=s.no if s else None))
            j.note_web_update("ro_nghe", final)
        return await self._edit(student_key, revision, change)

    async def remove_career(self, student_key: str, revision: int, name: str) -> Journey:
        def change(j: Journey) -> None:
            c = self._basket(j, name)
            j.basket.remove(c)
            j.note_web_update("ro_nghe", c.name)
        return await self._edit(student_key, revision, change)

    async def put_career_form(self, student_key: str, revision: int, name: str, form: dict[str, str]) -> Journey:
        allowed = ho_so.career_form()
        unknown = sorted(set(form) - set(allowed))
        if unknown:
            raise EditRejected(f"unknown career form items: {', '.join(unknown)}")
        if any(len(v) > TEXT_MAX for v in form.values()):
            raise EditRejected(f"career form items hold at most {TEXT_MAX} characters")

        def change(j: Journey) -> None:
            c = self._basket(j, name)
            new = {k: form.get(k, "").strip() for k in allowed if form.get(k, "").strip()}
            old_keys = set(c.student_keys)
            # the student owns an item they changed, until they clear it (then the chat may fill it again)
            mine = {k for k in new if new[k] != c.bieu_mau.get(k, "") or k in old_keys}
            c.bieu_mau = new
            c.student_keys = sorted(mine | (old_keys & {"ly_do_chon"}))
            j.note_web_update("bieu_mau_nghe", c.name)
        return await self._edit(student_key, revision, change)

    async def put_career_reason(self, student_key: str, revision: int, name: str, reason: str) -> Journey:
        def change(j: Journey) -> None:
            c = self._basket(j, name)
            c.ly_do_chon = reason.strip()
            keys = set(c.student_keys)
            keys.add("ly_do_chon") if c.ly_do_chon else keys.discard("ly_do_chon")
            c.student_keys = sorted(keys)
            j.note_web_update("ly_do_chon", c.name)
        return await self._edit(student_key, revision, change)

    # ------------------------------------------------------------- steps 3-5: forms

    async def put_schools(self, student_key: str, revision: int, form: SchoolsForm) -> Journey:
        def change(j: Journey) -> None:
            j.schools = form.model_copy(update={"updated_at": utcnow()})
            j.note_web_update("schools")
        return await self._edit(student_key, revision, change)

    async def put_experience(self, student_key: str, revision: int, form: ExperienceForm) -> Journey:
        def change(j: Journey) -> None:
            j.experience = form.model_copy(update={"updated_at": utcnow()})
            j.note_web_update("experience")
        return await self._edit(student_key, revision, change)

    async def put_decision(self, student_key: str, revision: int, nghe: str, truong: str, ly_do: str) -> Journey:
        def change(j: Journey) -> None:
            s = j.current_session
            j.quyet_dinh = Decision(nghe=nghe.strip(), truong=truong.strip(), ly_do=ly_do.strip(), source="student",
                                    session_no=s.no if s else None) if nghe.strip() else None
            j.note_web_update("quyet_dinh", nghe.strip())
        return await self._edit(student_key, revision, change)

    async def put_plan(self, student_key: str, revision: int, form: SmartPlan) -> Journey:
        def change(j: Journey) -> None:
            j.plan = form.model_copy(update={"updated_at": utcnow()})
            j.note_web_update("plan")
        return await self._edit(student_key, revision, change)

    # ------------------------------------------------------------- appointments

    async def set_appointment(self, student_key: str, revision: int, appointment_id: int, done: bool) -> Journey:
        def change(j: Journey) -> None:
            a = next((x for x in j.appointments if x.id == appointment_id), None)
            if a is None:
                raise ItemNotFound(f"appointment {appointment_id}")
            a.done = done
            a.done_by = "student" if done else None
        return await self._edit(student_key, revision, change)

    # ------------------------------------------------------------- delete

    async def delete_student(self, student_key: str) -> dict:
        async with self.lock.hold(student_key):
            journey = await self.journeys.delete(student_key)
            messages = await self.messages.delete_student(student_key)
        return {"journey_deleted": journey, "messages_deleted": messages}
