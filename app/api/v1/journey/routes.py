"""
Journey REST API (Backend -> AI-Service, header X-Internal-Key). Backend authenticates the student and
maps them to `student_key` (`user-{userId}`, the same key the WebSocket uses once Backend sends user_id).

Every edit carries the `revision` the page was rendered from; a stale revision returns 409 and the page
reloads. While a chat turn holds the student's lock an edit waits, then returns 423.
"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.api.deps import get_journey_service, verify_internal_key
from app.database.journey_repository import RevisionConflict
from app.schemas.journey import SHORT_MAX, TEXT_MAX, ExperienceForm, SchoolsForm, SmartPlan
from app.services.journey_service import EditRejected, ItemNotFound, JourneyService
from app.utils.student_lock import LockTimeout

router = APIRouter(prefix="/journey", dependencies=[Depends(verify_internal_key)])


# ------------------------------------------------------------------ bodies


class Edit(BaseModel):
    revision: int = Field(..., ge=0)


class SlotText(Edit):
    text: str = Field(..., min_length=1, max_length=TEXT_MAX)


class CareerCreate(Edit):
    name: str = Field(..., min_length=1, max_length=SHORT_MAX)


class CareerFormUpdate(Edit):
    bieu_mau: dict[str, str]


class CareerReasonUpdate(Edit):
    ly_do_chon: str = Field("", max_length=TEXT_MAX)


class SchoolsUpdate(Edit):
    form: SchoolsForm


class ExperienceUpdate(Edit):
    form: ExperienceForm


class DecisionUpdate(Edit):
    nghe: str = Field("", max_length=SHORT_MAX)  # empty clears the decision
    truong: str = Field("", max_length=SHORT_MAX)
    ly_do: str = Field("", max_length=TEXT_MAX)


class PlanUpdate(Edit):
    form: SmartPlan


class AppointmentUpdate(Edit):
    done: bool


# ------------------------------------------------------------------ helpers


async def _apply(coro) -> dict:
    try:
        return JourneyService.view(await coro)
    except RevisionConflict:
        raise HTTPException(status_code=409, detail="Journey changed, reload and retry")
    except ItemNotFound as e:
        raise HTTPException(status_code=404, detail=f"Not found: {e}")
    except EditRejected as e:
        raise HTTPException(status_code=422, detail=str(e))
    except LockTimeout:
        raise HTTPException(status_code=423, detail="A chat turn is in progress, retry shortly")


# ------------------------------------------------------------------ read


@router.get("/{student_key}")
async def get_journey(student_key: str, svc: JourneyService = Depends(get_journey_service)) -> dict:
    return JourneyService.view(await svc.get(student_key))


@router.get("/{student_key}/sessions")
async def list_sessions(student_key: str, svc: JourneyService = Depends(get_journey_service)) -> list[dict]:
    return [s.model_dump(mode="json") for s in await svc.sessions(student_key)]


@router.get("/{student_key}/messages")
async def list_messages(student_key: str, limit: int = Query(50, ge=1, le=200), before: datetime | None = None,
                        session_no: int | None = None,
                        svc: JourneyService = Depends(get_journey_service)) -> list[dict]:
    items = await svc.messages_page(student_key, limit=limit, before=before, session_no=session_no)
    return [m.model_dump(mode="json") for m in items]


# ------------------------------------------------------------------ step 1: slots


@router.post("/{student_key}/slots/{slot}")
async def add_slot_item(student_key: str, slot: str, body: SlotText,
                        svc: JourneyService = Depends(get_journey_service)) -> dict:
    return await _apply(svc.add_slot_item(student_key, body.revision, slot, body.text))


@router.patch("/{student_key}/slots/{slot}/{item_id}")
async def update_slot_item(student_key: str, slot: str, item_id: int, body: SlotText,
                           svc: JourneyService = Depends(get_journey_service)) -> dict:
    return await _apply(svc.update_slot_item(student_key, body.revision, slot, item_id, body.text))


@router.delete("/{student_key}/slots/{slot}/{item_id}")
async def delete_slot_item(student_key: str, slot: str, item_id: int, revision: int = Query(..., ge=0),
                           svc: JourneyService = Depends(get_journey_service)) -> dict:
    return await _apply(svc.delete_slot_item(student_key, revision, slot, item_id))


# ------------------------------------------------------------------ step 2: basket


@router.post("/{student_key}/basket")
async def add_career(student_key: str, body: CareerCreate,
                     svc: JourneyService = Depends(get_journey_service)) -> dict:
    return await _apply(svc.add_career(student_key, body.revision, body.name))


@router.delete("/{student_key}/basket/{name:path}")
async def remove_career(student_key: str, name: str, revision: int = Query(..., ge=0),
                        svc: JourneyService = Depends(get_journey_service)) -> dict:
    return await _apply(svc.remove_career(student_key, revision, name))


@router.put("/{student_key}/basket/{name:path}/form")
async def put_career_form(student_key: str, name: str, body: CareerFormUpdate,
                          svc: JourneyService = Depends(get_journey_service)) -> dict:
    return await _apply(svc.put_career_form(student_key, body.revision, name, body.bieu_mau))


@router.put("/{student_key}/basket/{name:path}/reason")
async def put_career_reason(student_key: str, name: str, body: CareerReasonUpdate,
                            svc: JourneyService = Depends(get_journey_service)) -> dict:
    return await _apply(svc.put_career_reason(student_key, body.revision, name, body.ly_do_chon))


# ------------------------------------------------------------------ steps 3-5


@router.put("/{student_key}/forms/schools")
async def put_schools(student_key: str, body: SchoolsUpdate,
                      svc: JourneyService = Depends(get_journey_service)) -> dict:
    return await _apply(svc.put_schools(student_key, body.revision, body.form))


@router.put("/{student_key}/forms/experience")
async def put_experience(student_key: str, body: ExperienceUpdate,
                         svc: JourneyService = Depends(get_journey_service)) -> dict:
    return await _apply(svc.put_experience(student_key, body.revision, body.form))


@router.put("/{student_key}/decision")
async def put_decision(student_key: str, body: DecisionUpdate,
                       svc: JourneyService = Depends(get_journey_service)) -> dict:
    return await _apply(svc.put_decision(student_key, body.revision, body.nghe, body.truong, body.ly_do))


@router.put("/{student_key}/forms/plan")
async def put_plan(student_key: str, body: PlanUpdate, svc: JourneyService = Depends(get_journey_service)) -> dict:
    return await _apply(svc.put_plan(student_key, body.revision, body.form))


@router.patch("/{student_key}/appointments/{appointment_id}")
async def set_appointment(student_key: str, appointment_id: int, body: AppointmentUpdate,
                          svc: JourneyService = Depends(get_journey_service)) -> dict:
    return await _apply(svc.set_appointment(student_key, body.revision, appointment_id, body.done))


# ------------------------------------------------------------------ delete


@router.delete("/{student_key}")
async def delete_student(student_key: str, svc: JourneyService = Depends(get_journey_service)) -> dict:
    try:
        return await svc.delete_student(student_key)
    except LockTimeout:
        raise HTTPException(status_code=423, detail="A chat turn is in progress, retry shortly")
