"""
Agent instructions = 3 layers:
  1. agent/system.md       fixed (first, so it is cached)
  2. agent/steps/<n>.md    the card of the CURRENT step only (the anchor: the agent sees one step at a time)
  3. agent/briefing.md     rebuilt every turn from the journey, without an LLM call
This module only selects data; wording lives in the templates.
"""

from __future__ import annotations

from app.schemas.journey import STEP_DONE, Journey
from app.services.companion import ho_so
from app.services.companion import labels as L
from app.services.companion.progress import full_slots, missing, step_ready, steps_view, stuck_slot
from app.services.companion.session import SessionTransition, describe_gap
from app.services.knowledge import holland
from app.utils.prompt_loader import render

SYSTEM = render("companion/agent/system.md")
WELCOME = render("companion/agent/welcome.md")

STEP_CARDS = {
    0: "0_gioi_thieu", 1: "1_hieu_ban_than", 2: "2_hieu_nghe", 3: "3_hieu_truong", 4: "4_trai_nghiem",
    5: "5_ke_hoach", STEP_DONE: "done",
}


def step_card(step: int) -> str:
    return render(f"companion/agent/steps/{STEP_CARDS[step]}.md")


def profile_view(j: Journey) -> list[dict]:
    """Step-1 slots that have data, in ho_so.yaml order."""
    out = []
    for key, d in ho_so.slots().items():
        items = [{"text": i.text, "edited": i.edited or i.source == "student"} for i in j.slot(key) if i.text.strip()]
        if items:
            out.append({"key": key, "label": d.label, "entries": items})
    return out


def forms_overview(j: Journey) -> dict:
    p = j.plan
    labels = ho_so.smart()["dau"]
    rows = [r for r in p.rows if r.cu_the.strip()]
    d = j.quyet_dinh
    return {
        "schools": [{"career": e.career, "school_name": e.school_name, "has_cutoff": bool(e.cutoff_scores.strip())}
                    for e in j.schools.entries],
        "experience": [{"career": e.career, "fit_score": e.fit_score} for e in j.experience.entries],
        "decision": {"nghe": d.nghe, "truong": d.truong, "ly_do": d.ly_do} if d else None,
        "plan": None if p.is_empty() else {
            "header_missing": [labels[k] for k, v in p.header().items() if not v.strip()],
            "rows": len(rows), "smart_rows": sum(1 for r in rows if r.is_smart())},
    }


def _greeting(transition: SessionTransition | None) -> str | None:
    if transition is None or not transition.is_new:
        return None
    return transition.reason


def briefing_data(j: Journey, transition: SessionTransition | None = None, sensitive: bool = False) -> dict:
    """Variables for prompts/companion/agent/briefing.md (see the template header)."""
    s = j.current_session
    greeting = _greeting(transition)
    previous = [x for x in j.sessions[:-1] if x.summary]
    n = j.current_step
    return {
        "session_no": s.no if s else 1,
        "greeting": greeting,
        "gap_text": describe_gap(transition.gap) if greeting not in (None, "first") and transition.gap else "",
        "step": {"no": n, "label": ho_so.step_name(n)},
        "ready": 1 <= n <= 5 and step_ready(j, n),
        "next_label": ho_so.step_name(n + 1) if n < STEP_DONE else "",
        "missing": missing(j, n),
        "full": full_slots(j) if n == 1 else [],
        "stuck": stuck_slot(j) if n == 1 else None,
        "steps": steps_view(j),
        "profile": profile_view(j),
        "has_test": holland.has_result(j.test_json),
        "holland": holland.result_data(j.test_json) if holland.has_result(j.test_json) else None,
        "basket": [{"name": c.name, "on_map": c.on_map, "ly_do_chon": c.ly_do_chon, "filled": c.filled(),
                    "loi_the": c.bieu_mau.get("loi_the_voi_toi", ""), "kho_khan": c.bieu_mau.get("kho_khan_voi_toi", "")}
                   for c in j.basket],
        "forms": forms_overview(j),
        "web_updates": [{"label": L.web_form_label(u.form), "detail": u.detail} for u in j.unseen_web_updates()],
        "appointments": [a.model_dump() for a in j.open_appointments()],
        "previous_summary": {"no": previous[-1].no, "summary": previous[-1].summary} if previous else None,
        "head_summary": s.head_summary if s else "",
        "sensitive": sensitive,
    }


def build_briefing(j: Journey, transition: SessionTransition | None = None, sensitive: bool = False) -> str:
    return render("companion/agent/briefing.md", **briefing_data(j, transition, sensitive))


def build_instructions(j: Journey, transition: SessionTransition | None = None, sensitive: bool = False) -> str:
    return f"{SYSTEM}\n\n{step_card(j.current_step)}\n\n{build_briefing(j, transition, sensitive)}"
