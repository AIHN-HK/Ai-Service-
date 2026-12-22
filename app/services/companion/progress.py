"""
Progress rules, computed by code from the profile (no LLM): what each step still lacks and whether it is solid.

`current_step` is NOT derived from this: it is stored and changes only when the student agrees (tool
`chuyen_buoc`). Readiness only tells the agent when to invite the student to the next step.
Thresholds come from prompts/companion/ho_so.yaml > tieu_chi.
"""

from __future__ import annotations

from app.schemas.journey import STEP_DONE, Journey, Status
from app.services.companion import ho_so
from app.services.companion import labels as L
from app.utils.text import norm

STEPS = (1, 2, 3, 4, 5)


def _slot_counts(j: Journey) -> list[tuple[str, str, int, int]]:
    """(key, label, have, need) of each required step-1 slot."""
    out = []
    for key, d in ho_so.slots().items():
        if d.bat_buoc:
            out.append((key, d.label, sum(1 for i in j.slot(key) if i.text.strip()), max(1, d.toi_thieu)))
    return out


def _slot_missing(j: Journey) -> list[str]:
    return [L.missing("o", label=label, need=need, have=have)
            for _, label, have, need in _slot_counts(j) if have < need]


def full_slots(j: Journey) -> list[str]:
    """Labels of the required step-1 slots that already have enough items."""
    return [label for _, label, have, need in _slot_counts(j) if have >= need]


def stuck_slot(j: Journey) -> str | None:
    """Labels of the full slots the last N recorded turns of this session only wrote to, or None.

    N = ho_so.yaml > tieu_chi > lap_o_du. Lets the briefing nudge the agent toward a slot still missing.
    """
    n = int(ho_so.criteria().get("lap_o_du", 2))
    s = j.current_session
    if s is None or n < 1:
        return None
    full = {key for key, _, have, need in _slot_counts(j) if have >= need}
    by_turn: dict[int, set[str]] = {}
    for key, items in j.slots.items():
        for i in items:
            if i.source == "chat" and i.session_no == s.no and i.turn is not None and i.text.strip():
                by_turn.setdefault(i.turn, set()).add(key)
    recent = [by_turn[t] for t in sorted(by_turn)[-n:]]
    if len(recent) < n:
        return None
    keys = set().union(*recent)
    if not keys <= full:
        return None
    return ", ".join(d.label for k, d in ho_so.slots().items() if k in keys)


def _careers_missing(j: Journey) -> list[str]:
    c = ho_so.criteria()
    out = []
    lo, hi = c["ro_nghe_min"], c["ro_nghe_max"]
    if not lo <= len(j.basket) <= hi:
        out.append(L.missing("ro_nghe", have=len(j.basket), min=lo, max=hi))
    form = ho_so.career_form()
    reason_label = ho_so.career_slots()["ly_do_chon"]["label"]
    for b in j.basket:
        items = [] if b.ly_do_chon.strip() else [reason_label]
        items += [form[k] for k in c["bieu_mau_bat_buoc"] if not b.bieu_mau.get(k, "").strip()]
        if items:
            out.append(L.missing("nghe_o", career=b.name, items=items))
        if b.filled() < c["bieu_mau_toi_thieu"]:
            out.append(L.missing("nghe_bieu_mau", career=b.name, have=b.filled(), need=c["bieu_mau_toi_thieu"]))
    return out


def _schools_missing(j: Journey) -> list[str]:
    if not j.basket:
        return [L.missing("truong_chua_co_ro")]
    covered = {norm(e.career) for e in j.schools.entries if e.school_name.strip() and e.cutoff_scores.strip()}
    uncovered = [b.name for b in j.basket if norm(b.name) not in covered]
    return [L.missing("truong", careers=uncovered)] if uncovered else []


def _experience_missing(j: Journey) -> list[str]:
    out = []
    if not any(e.tasks_done.strip() and e.fit_score for e in j.experience.entries):
        out.append(L.missing("trai_nghiem"))
    if j.quyet_dinh is None:
        out.append(L.missing("quyet_dinh"))
    return out


def _plan_missing(j: Journey) -> list[str]:
    c, s = ho_so.criteria(), ho_so.smart()
    p = j.plan
    out = []
    head = [s["dau"][k] for k, v in p.header().items() if not v.strip()]
    if head:
        out.append(L.missing("ke_hoach_dau", items=head))
    rows = [r for r in p.rows if r.cu_the.strip()]
    if len(rows) < c["ke_hoach_dong_toi_thieu"]:
        out.append(L.missing("ke_hoach_dong", have=len(rows), need=c["ke_hoach_dong_toi_thieu"]))
    groups = {r.nhom for r in rows}
    lacking = [s["nhom"][g] for g in c["ke_hoach_nhom_bat_buoc"] if g not in groups]
    if lacking:
        out.append(L.missing("ke_hoach_nhom", groups=lacking))
    not_smart = sum(1 for r in rows if not r.is_smart())
    if not_smart:
        out.append(L.missing("ke_hoach_smart", count=not_smart))
    return out


_MISSING = {1: _slot_missing, 2: _careers_missing, 3: _schools_missing, 4: _experience_missing, 5: _plan_missing}


def missing(j: Journey, step: int) -> list[str]:
    """What step `step` (1-5) still lacks to be solid, as short phrases; [] when solid. Steps 0 and 6: []."""
    fn = _MISSING.get(step)
    return fn(j) if fn else []


def step_ready(j: Journey, step: int) -> bool:
    return not missing(j, step)


def has_data(j: Journey, step: int) -> bool:
    if step == 1:
        return any(i.text.strip() for items in j.slots.values() for i in items)
    if step == 2:
        return bool(j.basket)
    if step == 3:
        return bool(j.schools.entries)
    if step == 4:
        return bool(j.experience.entries) or j.quyet_dinh is not None
    if step == 5:
        return not j.plan.is_empty()
    return False


def step_status(j: Journey, step: int) -> Status:
    if step_ready(j, step):
        return "solid"
    if has_data(j, step) or step == j.current_step:
        return "in_progress"
    return "not_started"


def steps_view(j: Journey) -> list[dict]:
    """The 5 steps for the journey page and the briefing: label, status, current, what is missing."""
    out = []
    for n in STEPS:
        miss = missing(j, n)
        status = "solid" if not miss else ("in_progress" if (has_data(j, n) or n == j.current_step) else "not_started")
        out.append({"step": n, "label": ho_so.step_name(n), "status": status,
                    "status_label": L.status_label(status), "current": n == j.current_step, "missing": miss})
    return out


def can_finish(j: Journey) -> bool:
    return step_ready(j, 5)


__all__ = ["STEPS", "STEP_DONE", "missing", "full_slots", "stuck_slot", "step_ready", "has_data", "step_status",
           "steps_view", "can_finish"]
