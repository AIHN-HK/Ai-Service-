"""
Career-guidance journey of one student: one MongoDB document per student, across every chat and session.

Follows the 5 steps of the guidance process (slides kakaka1.pdf), plus step 0 (getting to know the app)
and step 6 (journey done):
  1. Understand yourself     -> slots filled by the chat (with quotes) and editable on the web
  2. Understand careers      -> basket of 2-5 careers; per career a reason and the 11-item career form
  3. Understand schools      -> schools form, filled by the student on the web
  4. Experience and decide   -> experience form (web) + decision (chat or web)
  5. Plan                    -> SMART plan, filled by the student on the web
The slot keys, labels and thresholds live in prompts/companion/ho_so.yaml (services/companion/ho_so.py).
`current_step` is stored and only changes through the agent tool `chuyen_buoc`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Status = Literal["not_started", "in_progress", "solid"]
Source = Literal["chat", "student", "backend"]
Author = Literal["chat", "student"]
GuardLabel = Literal["binh_thuong", "nhay_cam", "nguy_hiem"]
WebForm = Literal["ho_so", "ro_nghe", "bieu_mau_nghe", "ly_do_chon", "schools", "experience", "quyet_dinh", "plan"]
SmartGroup = Literal["hieu_ban_than", "tim_hieu_nganh", "tim_hieu_truong", "hoc_tap", "ky_nang_mem", "trai_nghiem",
                     "khac"]
Resource = Literal["ca_nhan", "gia_dinh", "nha_truong", "to_chuc"]

STEP_MIN, STEP_MAX, STEP_DONE = 0, 6, 6
STATUS_ORDER: dict[str, int] = {"not_started": 0, "in_progress": 1, "solid": 2}

TEXT_MAX = 2000
SHORT_MAX = 300
MAX_SCHOOLS_PER_CAREER = 5
MAX_FORM_ENTRIES = 25
MAX_WEB_UPDATES = 50


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _key(text: str) -> str:
    return " ".join(text.casefold().split())


# ------------------------------------------------------------------ step 1: slots


class SlotItem(BaseModel):
    id: int
    text: str = Field(max_length=TEXT_MAX)
    quote: str | None = None  # the student's own words (chat only)
    source: Source = "chat"
    edited: bool = False  # the student edited it on the web: never overwritten by the chat
    session_no: int | None = None
    turn: int | None = None
    created_at: datetime = Field(default_factory=utcnow)


# ------------------------------------------------------------------ step 2: career basket


class BasketCareer(BaseModel):
    name: str = Field(min_length=1, max_length=SHORT_MAX)
    on_map: bool = False
    added_by: Author = "chat"
    added_session: int | None = None
    ly_do_chon: str = Field("", max_length=TEXT_MAX)
    bieu_mau: dict[str, str] = Field(default_factory=dict)  # career form, keys in ho_so.yaml > bieu_mau_nghe
    student_keys: list[str] = Field(default_factory=list)  # fields the student wrote: the chat does not touch them

    def filled(self) -> int:
        return sum(1 for v in self.bieu_mau.values() if v.strip())


# ------------------------------------------------------------------ steps 3-4: forms filled by the student


class SchoolEntry(BaseModel):
    """School form (10 items) for one school of one career."""

    career: str = Field(min_length=1, max_length=SHORT_MAX)
    school_name: str = Field(min_length=1, max_length=SHORT_MAX)
    admission_combination: str = Field("", max_length=TEXT_MAX)
    cutoff_scores: str = Field("", max_length=TEXT_MAX)  # at least the last 3 years
    quota: str = Field("", max_length=TEXT_MAX)
    admission_method: str = Field("", max_length=TEXT_MAX)
    environment: str = Field("", max_length=TEXT_MAX)
    location: str = Field("", max_length=TEXT_MAX)
    dormitory: str = Field("", max_length=TEXT_MAX)
    tuition: str = Field("", max_length=TEXT_MAX)
    job_network: str = Field("", max_length=TEXT_MAX)


class SchoolsForm(BaseModel):
    entries: list[SchoolEntry] = Field(default_factory=list, max_length=MAX_FORM_ENTRIES)
    updated_at: datetime | None = None

    @model_validator(mode="after")
    def _max_per_career(self) -> SchoolsForm:
        counts: dict[str, int] = {}
        for e in self.entries:
            k = _key(e.career)
            counts[k] = counts.get(k, 0) + 1
            if counts[k] > MAX_SCHOOLS_PER_CAREER:
                raise ValueError(f"at most {MAX_SCHOOLS_PER_CAREER} schools per career ('{e.career}')")
        return self


class ExperienceEntry(BaseModel):
    """Experience form (5 items) for one career."""

    career: str = Field(min_length=1, max_length=SHORT_MAX)
    tasks_done: str = Field("", max_length=TEXT_MAX)
    liked: str = Field("", max_length=TEXT_MAX)
    disliked: str = Field("", max_length=TEXT_MAX)
    required_qualities: str = Field("", max_length=TEXT_MAX)
    fit_score: int | None = Field(None, ge=1, le=10)


class ExperienceForm(BaseModel):
    entries: list[ExperienceEntry] = Field(default_factory=list, max_length=MAX_FORM_ENTRIES)
    updated_at: datetime | None = None


class Decision(BaseModel):
    """Step 4: the career and school the student chose (recorded by the chat when the student says so, or on the web)."""

    nghe: str = Field(min_length=1, max_length=SHORT_MAX)
    truong: str = Field("", max_length=SHORT_MAX)
    ly_do: str = Field("", max_length=TEXT_MAX)
    source: Author = "chat"
    session_no: int | None = None
    at: datetime = Field(default_factory=utcnow)


# ------------------------------------------------------------------ step 5: SMART plan


class SmartRow(BaseModel):
    """One activity of the plan: general group + S, M, A, R, T columns."""

    nhom: SmartGroup = "khac"
    cu_the: str = Field("", max_length=TEXT_MAX)  # Specific
    ket_qua: str = Field("", max_length=TEXT_MAX)  # Measurable
    cach_thuc: str = Field("", max_length=TEXT_MAX)  # Achievable
    nguon_luc: list[Resource] = Field(default_factory=list)  # Realistic
    nguon_luc_ghi_chu: str = Field("", max_length=TEXT_MAX)
    thoi_gian: str = Field("", max_length=SHORT_MAX)  # Time-bound

    def missing_columns(self) -> list[str]:
        cols = {"cu_the": self.cu_the, "ket_qua": self.ket_qua, "cach_thuc": self.cach_thuc,
                "nguon_luc": "x" if (self.nguon_luc or self.nguon_luc_ghi_chu.strip()) else "",
                "thoi_gian": self.thoi_gian}
        return [k for k, v in cols.items() if not v.strip()]

    def is_smart(self) -> bool:
        return not self.missing_columns()


class SmartPlan(BaseModel):
    uoc_mo: str = Field("", max_length=TEXT_MAX)
    muc_tieu_ngan_han: str = Field("", max_length=TEXT_MAX)
    muc_tieu_dai_han: str = Field("", max_length=TEXT_MAX)
    cam_ket: str = Field("", max_length=TEXT_MAX)
    rows: list[SmartRow] = Field(default_factory=list, max_length=60)
    updated_at: datetime | None = None

    def header(self) -> dict[str, str]:
        return {"uoc_mo": self.uoc_mo, "muc_tieu_ngan_han": self.muc_tieu_ngan_han,
                "muc_tieu_dai_han": self.muc_tieu_dai_han, "cam_ket": self.cam_ket}

    def is_empty(self) -> bool:
        return not self.rows and not any(v.strip() for v in self.header().values())


# ------------------------------------------------------------------ appointments, sessions, events


class Appointment(BaseModel):
    id: int
    text: str = Field(max_length=TEXT_MAX)
    session_no: int
    turn: int | None = None
    by: Literal["agent", "recorder"] = "agent"
    done: bool = False
    done_by: Author | None = None


class WebUpdate(BaseModel):
    """The student saved something on the journey page; the next chat turn mentions it, then marks it seen."""

    form: WebForm
    detail: str = ""  # e.g. the career name, the slot label
    at: datetime = Field(default_factory=utcnow)
    seen: bool = False


class SafetyEvent(BaseModel):
    """A turn the guard labelled dangerous. Never stores the message text."""

    at: datetime
    session_no: int
    turn: int
    label: GuardLabel


class SessionMeta(BaseModel):
    """A counselling session (buổi): a run of turns on one day without a long gap, inside one Backend chat."""

    no: int
    chat_session_id: int
    started_at: datetime
    last_at: datetime
    ended_at: datetime | None = None
    turns: int = 0
    rolling_summary: str = ""  # updated by the recorder after each turn
    summary: str | None = None  # frozen when the session closes
    head_summary: str = ""  # compressed beginning of a long session
    compressed_turns: int = 0  # turns covered by head_summary


class Journey(BaseModel):
    student_key: str
    revision: int = 0
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)

    test_json: dict | None = None  # latest Holland result from Backend
    profile_json: dict = Field(default_factory=dict)  # latest profile from Backend

    current_step: int = Field(0, ge=STEP_MIN, le=STEP_MAX)
    slots: dict[str, list[SlotItem]] = Field(default_factory=dict)  # keys in ho_so.yaml > o
    basket: list[BasketCareer] = Field(default_factory=list)
    schools: SchoolsForm = Field(default_factory=SchoolsForm)
    experience: ExperienceForm = Field(default_factory=ExperienceForm)
    quyet_dinh: Decision | None = None
    plan: SmartPlan = Field(default_factory=SmartPlan)

    appointments: list[Appointment] = Field(default_factory=list)
    sessions: list[SessionMeta] = Field(default_factory=list)
    cap_nhat_web: list[WebUpdate] = Field(default_factory=list)
    safety_events: list[SafetyEvent] = Field(default_factory=list)
    log: list[str] = Field(default_factory=list)  # step changes, tool refusals, ... (capped)

    # ------------------------------------------------------------- helpers

    @property
    def current_session(self) -> SessionMeta | None:
        return self.sessions[-1] if self.sessions else None

    @property
    def done(self) -> bool:
        return self.current_step == STEP_DONE

    def slot(self, key: str) -> list[SlotItem]:
        return self.slots.get(key, [])

    def next_slot_id(self) -> int:
        return max((i.id for items in self.slots.values() for i in items), default=0) + 1

    def find_slot_item(self, item_id: int) -> tuple[str, SlotItem] | None:
        for key, items in self.slots.items():
            for i in items:
                if i.id == item_id:
                    return key, i
        return None

    def open_appointments(self) -> list[Appointment]:
        return [a for a in self.appointments if not a.done]

    def next_appointment_id(self) -> int:
        return max((a.id for a in self.appointments), default=0) + 1

    def find_basket(self, name: str | None) -> BasketCareer | None:
        if not name:
            return None
        key = _key(name)
        return next((c for c in self.basket if _key(c.name) == key), None)

    def unseen_web_updates(self) -> list[WebUpdate]:
        return [u for u in self.cap_nhat_web if not u.seen]

    def note_web_update(self, form: WebForm, detail: str = "", at: datetime | None = None) -> None:
        """Record a web save; an unseen entry for the same form and detail is refreshed, not duplicated."""
        at = at or utcnow()
        same = next((u for u in self.cap_nhat_web if not u.seen and u.form == form and u.detail == detail), None)
        if same:
            same.at = at
        else:
            self.cap_nhat_web.append(WebUpdate(form=form, detail=detail, at=at))
        if len(self.cap_nhat_web) > MAX_WEB_UPDATES:
            del self.cap_nhat_web[: len(self.cap_nhat_web) - MAX_WEB_UPDATES]

    def add_log(self, entry: str, keep: int = 200) -> None:
        self.log.append(entry)
        if len(self.log) > keep:
            del self.log[: len(self.log) - keep]
