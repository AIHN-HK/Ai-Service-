"""
Agent tools. Each tool is a plain function `_name(ctx, ...)` (unit tests call it directly) plus a `function_tool`
wrapper for the SDK. This module only holds logic; wording sent to the agent is in prompts/companion/tools/:
tool and parameter descriptions (descriptions.yaml), short replies (replies.yaml), multi-line results (*.md).

Business rules kept in code: the step changes only through `chuyen_buoc` (one step forward at a time, back any
time, done only when the plan is solid); career names come from the career map; the basket holds at most N careers;
at most N lookups (search_knowledge + search_web) per turn, each with a timeout.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Literal
from urllib.parse import urlparse

from agents import FunctionTool, RunContextWrapper, function_tool

from app.core.config import settings
from app.database.message_repository import MessageRepository
from app.schemas.journey import STEP_DONE, Appointment, BasketCareer, Decision, Journey
from app.services.companion import ho_so
from app.services.companion.progress import missing
from app.services.companion.session import SessionTransition
from app.services.knowledge import career_map, holland
from app.services.knowledge.search import Hit, KnowledgeBase, SearchUnavailable, WebSearch
from app.utils.prompt_loader import load_yaml, render, render_phrase
from app.utils.text import overlap_score

logger = logging.getLogger(__name__)

_REPLIES = "companion/tools/replies.yaml"


def _say(key: str, **variables) -> str:
    return render_phrase(_REPLIES, key, **variables)


@dataclass
class TurnContext:
    journey: Journey
    turn: int
    messages: MessageRepository
    transition: SessionTransition | None = None  # only on the first turn of a session
    sensitive: bool = False  # guard label of this turn is "nhay_cam"
    events: list[str] = field(default_factory=list)  # what happened this turn (step changes, basket, ...)
    kb: KnowledgeBase | None = None  # search_knowledge backend (Qdrant); None = not available
    web: WebSearch | None = None  # search_web backend (Tavily); None = not available
    lookups: int = 0  # search_knowledge + search_web calls this turn

    @property
    def session_no(self) -> int:
        s = self.journey.current_session
        return s.no if s else 1

    def note(self, msg: str) -> None:
        self.events.append(msg)
        self.journey.add_log(f"buổi {self.session_no} lượt {self.turn}: {msg}")


# ------------------------------------------------------------------ plain functions


def _read_journey(ctx: TurnContext) -> str:
    j = ctx.journey
    slots = []
    for key, d in ho_so.slots().items():
        items = [i.model_dump() for i in j.slot(key) if i.text.strip()]
        if items:
            slots.append({"label": d.label, "entries": items})
    basket = [{"name": c.name, "on_map": c.on_map, "by_student": c.added_by == "student", "ly_do_chon": c.ly_do_chon,
               "loi_the": c.bieu_mau.get("loi_the_voi_toi", ""), "kho_khan": c.bieu_mau.get("kho_khan_voi_toi", "")}
              for c in j.basket]
    d = j.quyet_dinh
    return render("companion/tools/read_journey.md", step={"no": j.current_step, "label": ho_so.step_name(j.current_step)},
                  slots=slots, basket=basket,
                  decision={"nghe": d.nghe, "truong": d.truong, "ly_do": d.ly_do} if d else None)


async def _search_past_sessions(ctx: TurnContext, query: str) -> str:
    limit, cut = settings.COMPANION_SEARCH_RESULTS, settings.COMPANION_SEARCH_SNIPPET_CHARS
    candidates = await ctx.messages.list_other_sessions(ctx.journey.student_key, exclude_session_no=ctx.session_no)
    scored = [(overlap_score(query, m.content), i, m) for i, m in enumerate(candidates)]
    scored = [x for x in scored if x[0] > 0]
    scored.sort(key=lambda x: (-x[0], -x[1]))  # best match first, newer first on ties
    results = [{"session_no": m.session_no, "turn": m.turn, "role": m.role, "content": m.content[:cut]}
               for _, _, m in scored[:limit]]
    return render("companion/tools/search_past_sessions.md", results=results)


def _lookup_career_map(ctx: TurnContext, holland_group: str | None = None, cluster_letter: str | None = None,
                       career_name: str | None = None) -> str:
    if career_name:
        results = career_map.search_careers(career_name)
        return render("companion/tools/career_search.md", name=career_name, results=results,
                      similar=[] if results else career_map.similar_careers(career_name))
    if cluster_letter:
        found = career_map.cluster(cluster_letter)
        if found:
            return render("companion/tools/career_map_cluster.md", area=found[0], cluster=found[1])
        letter = cluster_letter.strip().upper()[:1]
        if career_map.missing_in_source(letter):
            return _say("career_map.cluster_missing_in_source", letter=letter)
        return _say("career_map.no_cluster", letter=cluster_letter)
    if holland_group:
        g = holland.normalize_group(holland_group)
        if g is None:
            return _say("career_map.bad_holland_group", group=holland_group)
        a = career_map.area(g)
        if a is None:
            return _say("career_map.no_area", group=g)
        return render("companion/tools/career_map_area.md", group=g, group_name=holland.GROUP_NAMES[g], area=a)
    return _say("career_map.missing_params")


def _update_career_basket(ctx: TurnContext, action: Literal["add", "remove"], career_name: str) -> str:
    j = ctx.journey
    name = career_name.strip()
    if action == "remove":
        existing = j.find_basket(name)
        if existing is None:
            return _say("basket.remove_missing", name=name, basket=[c.name for c in j.basket])
        j.basket.remove(existing)
        ctx.note(f"bỏ khỏi rổ: {existing.name}")
        return _say("basket.removed", name=existing.name, basket=[c.name for c in j.basket])
    canonical = career_map.find_career(name)
    final = canonical or name
    if j.find_basket(final):
        return _say("basket.exists", name=final)
    if len(j.basket) >= settings.COMPANION_BASKET_MAX:
        return _say("basket.full", max=settings.COMPANION_BASKET_MAX)
    j.basket.append(BasketCareer(name=final, on_map=canonical is not None, added_by="chat",
                                 added_session=ctx.session_no))
    ctx.note(f"thêm vào rổ: {final}" + ("" if canonical else " (ngoài bản đồ)"))
    return _say("basket.added", name=final, basket=[c.name for c in j.basket], on_map=canonical is not None,
                min=ho_so.criteria()["ro_nghe_min"])


def _read_student_forms(ctx: TurnContext, form: str | None = None) -> str:
    j = ctx.journey
    parts = ("careers", "schools", "experience", "plan")
    show = {p: (form in (None, "") or form == p or form not in parts) for p in parts}
    careers = [{"name": c.name, "ly_do_chon": c.ly_do_chon,
                "form": {k: c.bieu_mau[k] for k in ho_so.career_form() if c.bieu_mau.get(k, "").strip()}}
               for c in j.basket]
    return render("companion/tools/read_forms.md", show=show, careers=careers, form_labels=ho_so.career_form(),
                  schools=[e.model_dump() for e in j.schools.entries],
                  experience=[e.model_dump() for e in j.experience.entries],
                  plan=None if j.plan.is_empty() else j.plan.model_dump(), smart=ho_so.smart())


def _self_research_sources(ctx: TurnContext, topic: str) -> str:
    return render("companion/tools/sources.md", sources=career_map.sources(topic))


async def _lookup(ctx: TurnContext, kind: Literal["kb", "web"], query: str) -> tuple[list[Hit] | None, str | None]:
    """Shared gate for both lookups: empty query, per-turn cap, missing backend, timeout. Returns (hits, refusal)."""
    query = (query or "").strip()
    if not query:
        return None, _say("lookup.empty")
    if ctx.lookups >= settings.COMPANION_LOOKUP_MAX_PER_TURN:
        return None, _say("lookup.limit", max=settings.COMPANION_LOOKUP_MAX_PER_TURN)
    backend = ctx.kb if kind == "kb" else ctx.web
    if backend is None:
        return None, _say(f"lookup.{kind}_unavailable")
    ctx.lookups += 1
    limit = settings.COMPANION_KB_RESULTS if kind == "kb" else settings.COMPANION_WEB_RESULTS
    try:
        hits = await asyncio.wait_for(backend.search(query, limit), settings.COMPANION_LOOKUP_TIMEOUT_SECONDS)
    except (SearchUnavailable, asyncio.TimeoutError) as e:
        logger.warning("Lookup %s failed for '%s': %s", kind, query[:80], e or "timeout")
        return None, _say(f"lookup.{kind}_unavailable")
    ctx.note(f"{'tra kho tri thức' if kind == 'kb' else 'tìm web'}: {query} ({len(hits)} kết quả)")
    return hits, None


def _cut(text: str) -> str:
    n = settings.COMPANION_LOOKUP_CHARS
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + " …"


async def _search_knowledge(ctx: TurnContext, query: str) -> str:
    hits, refusal = await _lookup(ctx, "kb", query)
    if refusal:
        return refusal
    return render("companion/tools/knowledge_results.md", query=query.strip(),
                  hits=[{"title": h.title or h.source, "content": _cut(h.content)} for h in hits])


async def _search_web(ctx: TurnContext, query: str) -> str:
    hits, refusal = await _lookup(ctx, "web", query)
    if refusal:
        return refusal
    return render("companion/tools/web_results.md", query=query.strip(),
                  hits=[{"title": h.title, "url": h.source, "site": urlparse(h.source).netloc.removeprefix("www."),
                         "date": h.date[:10], "content": _cut(h.content)} for h in hits])


def _record_appointment(ctx: TurnContext, text: str) -> str:
    j = ctx.journey
    new_id = j.next_appointment_id()
    j.appointments.append(Appointment(id=new_id, text=text.strip(), session_no=ctx.session_no, turn=ctx.turn))
    ctx.note(f"hẹn việc [{new_id}]: {text.strip()}")
    return _say("appointment.recorded", id=new_id)


def _record_decision(ctx: TurnContext, nghe: str, truong: str = "", ly_do: str = "") -> str:
    j = ctx.journey
    nghe = nghe.strip()
    if not nghe:
        return _say("decision.empty")
    j.quyet_dinh = Decision(nghe=nghe, truong=(truong or "").strip(), ly_do=(ly_do or "").strip(), source="chat",
                            session_no=ctx.session_no)
    ctx.note(f"quyết định: {nghe}" + (f", {truong.strip()}" if truong and truong.strip() else ""))
    return _say("decision.recorded", nghe=nghe, truong=(truong or "").strip(), in_basket=j.find_basket(nghe) is not None)


def _chuyen_buoc(ctx: TurnContext, den_buoc: int) -> str:
    j = ctx.journey
    cur, n = j.current_step, den_buoc
    if not 1 <= n <= STEP_DONE:
        return _say("step.invalid")
    if n == cur:
        return _say("step.same", n=n)
    label = ho_so.step_name(n)
    if n < cur:
        j.current_step = n
        ctx.note(f"quay lại bước {n}")
        return _say("step.moved_back", n=n, label=label)
    if cur == 0 and n != 1:
        return _say("step.from_intro")
    if n > cur + 1:
        return _say("step.skip", current=cur)
    if n == STEP_DONE:
        lacking = missing(j, 5)
        if lacking:
            return _say("step.not_finished", missing=lacking)
        j.current_step = n
        ctx.note("xong hành trình")
        return _say("step.done")
    lacking = missing(j, cur)
    j.current_step = n
    if lacking:
        ctx.note(f"sang bước {n} sớm (bước {cur} còn thiếu {len(lacking)} điều)")
        return _say("step.moved_early", n=n, label=label, current=cur, missing=lacking)
    ctx.note(f"sang bước {n}")
    return _say("step.moved", n=n, label=label)


# ------------------------------------------------------------------ Agents SDK wrappers
# No docstrings: descriptions come from prompts/companion/tools/descriptions.yaml (_describe).


@function_tool(use_docstring_info=False)
def read_journey(ctx: RunContextWrapper[TurnContext]) -> str:
    return _read_journey(ctx.context)


@function_tool(use_docstring_info=False)
async def search_past_sessions(ctx: RunContextWrapper[TurnContext], query: str) -> str:
    return await _search_past_sessions(ctx.context, query)


@function_tool(use_docstring_info=False)
def lookup_career_map(ctx: RunContextWrapper[TurnContext], holland_group: str | None = None,
                      cluster_letter: str | None = None, career_name: str | None = None) -> str:
    return _lookup_career_map(ctx.context, holland_group, cluster_letter, career_name)


@function_tool(use_docstring_info=False)
def update_career_basket(ctx: RunContextWrapper[TurnContext], action: Literal["add", "remove"],
                         career_name: str) -> str:
    return _update_career_basket(ctx.context, action, career_name)


@function_tool(use_docstring_info=False)
def read_student_forms(ctx: RunContextWrapper[TurnContext], form: str | None = None) -> str:
    return _read_student_forms(ctx.context, form)


@function_tool(use_docstring_info=False)
def self_research_sources(ctx: RunContextWrapper[TurnContext], topic: str) -> str:
    return _self_research_sources(ctx.context, topic)


@function_tool(use_docstring_info=False)
async def search_knowledge(ctx: RunContextWrapper[TurnContext], query: str) -> str:
    return await _search_knowledge(ctx.context, query)


@function_tool(use_docstring_info=False)
async def search_web(ctx: RunContextWrapper[TurnContext], query: str) -> str:
    return await _search_web(ctx.context, query)


@function_tool(use_docstring_info=False)
def record_appointment(ctx: RunContextWrapper[TurnContext], text: str) -> str:
    return _record_appointment(ctx.context, text)


@function_tool(use_docstring_info=False)
def record_decision(ctx: RunContextWrapper[TurnContext], nghe: str, truong: str = "", ly_do: str = "") -> str:
    return _record_decision(ctx.context, nghe, truong, ly_do)


@function_tool(use_docstring_info=False)
def chuyen_buoc(ctx: RunContextWrapper[TurnContext], den_buoc: int) -> str:
    return _chuyen_buoc(ctx.context, den_buoc)


def _describe(tool: FunctionTool) -> FunctionTool:
    """Attach tool and parameter descriptions from descriptions.yaml; fail if parameters drift from the signature."""
    spec = load_yaml("companion/tools/descriptions.yaml")[tool.name]
    props = tool.params_json_schema.get("properties", {})
    params = spec.get("params") or {}
    if set(params) != set(props):
        raise ValueError(f"descriptions.yaml/{tool.name}: params {sorted(params)} != signature {sorted(props)}")
    tool.description = spec["description"].strip()
    for name, text in params.items():
        props[name]["description"] = text.strip()
    return tool


TOOLS = [_describe(t) for t in (
    read_journey, search_past_sessions, lookup_career_map, update_career_basket, read_student_forms,
    self_research_sources, search_knowledge, search_web, record_appointment, record_decision, chuyen_buoc,
)]
