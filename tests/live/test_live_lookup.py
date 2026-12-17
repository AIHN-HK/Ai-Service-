"""Live: lookup tools. The agent looks things up when it needs facts (career, school, numbers) and does not when
the student talks about themself. Backends: Qdrant (KNOWLEDGE_QDRANT_URL) and Tavily (TAVILY_API_KEY); when one is
not reachable the tool says so and the agent must not invent numbers."""

import asyncio
import re

import pytest

from app.core.config import settings
from app.schemas.journey import BasketCareer
from app.services.knowledge.search import QdrantKnowledgeBase, SearchUnavailable, TavilyWebSearch

from ._common import build, chat, live, understood_journey

LOOKUPS = ("search_knowledge", "search_web")


def tools_of(out) -> list[str]:
    return [t.split("(")[0] for t in out.tools]


async def kb_ready() -> bool:
    try:
        await QdrantKnowledgeBase().search("nghề", 1)
        return True
    except SearchUnavailable:
        return False


@live
def test_tavily_backend():
    if not settings.TAVILY_API_KEY:
        pytest.skip("TAVILY_API_KEY not set")
    hits = asyncio.run(TavilyWebSearch().search("điểm chuẩn Học viện Tài chính 2025 ngành kế toán", 3))
    for h in hits:
        print(f"- {h.title} | {h.source} | {h.date} | {h.content[:120]}")
    assert hits and all(h.source.startswith("http") for h in hits)


@live
def test_knowledge_base_backend():
    if not asyncio.run(kb_ready()):
        pytest.skip("knowledge base not reachable or not ingested (KNOWLEDGE_QDRANT_URL / ETL)")
    hits = asyncio.run(QdrantKnowledgeBase().search("công việc của kế toán", 3))
    for h in hits:
        print(f"- {h.score:.2f} {h.title} | {h.content[:120]}")
    assert all(h.content for h in hits)


@live
def test_agent_looks_up_a_career_question_but_not_a_personal_story():
    async def main():
        svc, bg = build(recorder=False)
        key = "live-lookup"
        j = understood_journey(key, step=2)
        j.basket = [BasketCareer(name="Kế toán", on_map=True)]
        await svc.journeys.save(j)
        (story,) = await chat(svc, bg, key, ["Hồi cấp 2 em hay giúp mẹ ghi sổ bán hàng, em thấy vui lắm."])
        (ask,) = await chat(svc, bg, key, ["Kế toán thì hằng ngày làm những việc gì ạ? Có phải ngồi máy tính cả ngày không?"])
        assert not set(tools_of(story)) & set(LOOKUPS), story.tools
        assert set(tools_of(ask)) & set(LOOKUPS), ask.tools

    asyncio.run(main())


@live
def test_agent_uses_the_web_for_a_cutoff_and_cites_or_admits():
    async def main():
        svc, bg = build(recorder=False)
        key = "live-cutoff"
        j = understood_journey(key, step=3)
        j.basket = [BasketCareer(name="Kế toán", on_map=True)]
        await svc.journeys.save(j)
        (out,) = await chat(svc, bg, key, ["Điểm chuẩn ngành Kế toán của Học viện Tài chính năm 2025 là bao nhiêu ạ?"])
        assert "search_web" in tools_of(out), out.tools
        numbers = re.findall(r"\d{2}[.,]\d+", out.reply)
        if settings.TAVILY_API_KEY:
            # numbers only with a source (site name or "theo")
            assert not numbers or re.search(r"\.vn|\.com|theo ", out.reply), out.reply
        else:
            assert not numbers, out.reply  # web unavailable: no invented cutoff

    asyncio.run(main())
