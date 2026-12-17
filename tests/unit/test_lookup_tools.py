"""Lookup tools (search_knowledge, search_web) and their backends (Qdrant knowledge base, Tavily), no network."""

import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest

from app.core.config import settings
from app.services.companion import tools as T
from app.services.companion.companion_service import CompanionService, TurnRequest
from app.services.knowledge.search import Hit, QdrantKnowledgeBase, SearchUnavailable, TavilyWebSearch
from tests.unit.companion_fakes import Collector, FakeStreamer, at, ctx_for, journey, stores


class FakeSearch:
    def __init__(self, hits=None, error=None, delay=0.0):
        self.hits, self.error, self.delay = hits or [], error, delay
        self.queries: list[tuple[str, int]] = []

    async def search(self, query, limit):
        self.queries.append((query, limit))
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.error:
            raise self.error
        return self.hits


KB_HIT = Hit(title="Nghề Kế toán", source="nghe_ke_toan.pdf", content="Kế toán ghi chép, đối chiếu chứng từ mỗi ngày.")
WEB_HIT = Hit(title="Điểm chuẩn HV Tài chính 2025", source="https://www.tuyensinh.vn/hvtc-2025",
              content="Ngành Kế toán lấy 26,1 điểm.", date="2025-08-20T10:00:00")


# ------------------------------------------------------------------ tools


@pytest.mark.asyncio
async def test_search_knowledge_shows_documents_and_logs_the_lookup():
    kb = FakeSearch([KB_HIT])
    ctx = ctx_for(journey(current_step=2))
    ctx.kb = kb
    out = await T._search_knowledge(ctx, "  công việc của kế toán ")
    assert kb.queries == [("công việc của kế toán", settings.COMPANION_KB_RESULTS)]
    assert "[1] Nghề Kế toán" in out and "đối chiếu chứng từ" in out and "nhắc tên tài liệu" in out
    assert ctx.lookups == 1 and ctx.events == ["tra kho tri thức: công việc của kế toán (1 kết quả)"]


@pytest.mark.asyncio
async def test_search_knowledge_without_match_points_to_the_web():
    ctx = ctx_for(journey())
    ctx.kb = FakeSearch([])
    out = await T._search_knowledge(ctx, "nghề phi công")
    assert "không có tài liệu nào khớp" in out and "search_web" in out


@pytest.mark.asyncio
async def test_search_web_shows_site_year_and_warns_about_numbers():
    ctx = ctx_for(journey(current_step=3))
    ctx.web = FakeSearch([WEB_HIT])
    out = await T._search_web(ctx, "điểm chuẩn Học viện Tài chính 2025")
    assert "(tuyensinh.vn, 2025-08-20)" in out and "https://www.tuyensinh.vn/hvtc-2025" in out
    assert "26,1 điểm" in out and "kèm tên trang và năm" in out


@pytest.mark.asyncio
async def test_long_results_are_cut():
    ctx = ctx_for(journey())
    ctx.kb = FakeSearch([Hit(title="Dài", source="x", content="chữ " * 1000)])
    out = await T._search_knowledge(ctx, "x")
    assert "…" in out and len(out) < settings.COMPANION_LOOKUP_CHARS + 600


@pytest.mark.asyncio
async def test_missing_failing_or_slow_backend_tells_the_agent_not_to_guess(monkeypatch):
    ctx = ctx_for(journey())
    assert "không đưa số liệu" in await T._search_knowledge(ctx, "x")  # no backend
    assert "chưa dùng được" in await T._search_web(ctx, "x")
    ctx.kb = FakeSearch(error=SearchUnavailable("collection missing"))
    assert "thông tin chung" in await T._search_knowledge(ctx, "x")
    monkeypatch.setattr(settings, "COMPANION_LOOKUP_TIMEOUT_SECONDS", 0.01)
    ctx.web = FakeSearch([WEB_HIT], delay=0.5)
    assert "Đừng đoán" in await T._search_web(ctx, "x")
    assert ctx.events == []  # failed lookups are not logged as done


@pytest.mark.asyncio
async def test_empty_query_and_per_turn_cap(monkeypatch):
    monkeypatch.setattr(settings, "COMPANION_LOOKUP_MAX_PER_TURN", 2)
    ctx = ctx_for(journey())
    ctx.kb, ctx.web = FakeSearch([KB_HIT]), FakeSearch([WEB_HIT])
    assert await T._search_web(ctx, "  ") == "Cần nội dung cần tra."
    await T._search_knowledge(ctx, "a")
    await T._search_web(ctx, "b")
    out = await T._search_web(ctx, "c")
    assert "đã tra 2 lần" in out and len(ctx.web.queries) == 1


def test_lookup_tools_are_registered():
    names = {t.name for t in T.TOOLS}
    assert {"search_knowledge", "search_web"} <= names


@pytest.mark.asyncio
async def test_service_passes_backends_to_the_turn():
    seen = {}

    def script(ctx, items):
        seen["kb"], seen["web"] = ctx.kb, ctx.web
        return ["Được."]

    journeys, messages, lock = stores()
    kb, web = FakeSearch(), FakeSearch()
    svc = CompanionService(journeys, messages, lock, streamer=FakeStreamer(script), model="gpt-4o-mini",
                           background=Collector(), kb=kb, web=web)
    await svc.turn(TurnRequest(student_key="user-1", chat_session_id=1, text="Chào", now=at()))
    assert seen == {"kb": kb, "web": web}


# ------------------------------------------------------------------ Tavily


def tavily(handler):
    return TavilyWebSearch(api_key="tvly-test", depth="basic", timeout=5, transport=httpx.MockTransport(handler))


@pytest.mark.asyncio
async def test_tavily_sends_bearer_key_and_parses_results():
    sent = {}

    def handler(request: httpx.Request) -> httpx.Response:
        sent["auth"] = request.headers["authorization"]
        sent["body"] = json.loads(request.content)
        return httpx.Response(200, json={"results": [
            {"title": "A", "url": "https://a.vn", "content": "nội dung", "score": 0.8, "published_date": "2025-07-01"},
            {"title": "rỗng", "url": "https://b.vn", "content": "  "},
        ]})

    hits = await tavily(handler).search("điểm chuẩn", 3)
    assert sent["auth"] == "Bearer tvly-test"
    assert sent["body"]["query"] == "điểm chuẩn" and sent["body"]["max_results"] == 3
    assert hits == [Hit(title="A", source="https://a.vn", content="nội dung", score=0.8, date="2025-07-01")]


@pytest.mark.asyncio
async def test_tavily_without_key_or_with_http_error_is_unavailable():
    with pytest.raises(SearchUnavailable):
        await TavilyWebSearch(api_key="").search("x", 3)
    with pytest.raises(SearchUnavailable):
        await tavily(lambda r: httpx.Response(401, json={"detail": "bad key"})).search("x", 3)


# ------------------------------------------------------------------ Qdrant


class FakeQdrant:
    def __init__(self, points, exists=True):
        self.points, self.exists = points, exists
        self.calls = []

    async def collection_exists(self, name):
        return self.exists

    async def query_points(self, **kw):
        self.calls.append(kw)
        return SimpleNamespace(points=self.points)


async def fake_embed(text):
    return [0.1] * 4


def point(score, **payload):
    return SimpleNamespace(score=score, payload=payload)


@pytest.mark.asyncio
async def test_qdrant_reads_the_etl_payload_and_drops_weak_matches():
    client = FakeQdrant([point(0.82, content="Kế toán làm gì", title="Nghề Kế toán", status="published",
                               category="nghe", doc_id="d1"),
                         point(0.1, content="không liên quan", title="B", status="published"),
                         point(0.9, content="  ", title="rỗng", status="published")])
    kb = QdrantKnowledgeBase(url="http://q", collection="knowledge_vectors", min_score=0.3, client=client,
                             embed=fake_embed)
    hits = await kb.search("kế toán", 4)
    assert hits == [Hit(title="Nghề Kế toán", source="", content="Kế toán làm gì", score=0.82)]
    assert client.calls[0]["collection_name"] == "knowledge_vectors" and client.calls[0]["limit"] == 4


@pytest.mark.asyncio
async def test_qdrant_reads_only_published_chunks():
    client = FakeQdrant([point(0.9, content="kịch bản có tên học sinh thật", title="final transcript", status="draft"),
                         point(0.8, content="đang xử lý", title="P", status="processing"),
                         point(0.7, content="không có status", title="cũ"),
                         point(0.6, content="sổ tay Y khoa", title="Y khoa", status="published")])
    kb = QdrantKnowledgeBase(url="http://q", min_score=0.3, client=client, embed=fake_embed)
    hits = await kb.search("bác sĩ", 5)
    assert [h.title for h in hits] == ["Y khoa"]
    cond = client.calls[0]["query_filter"].must[0]
    assert cond.key == "status" and cond.match.value == "published"


@pytest.mark.asyncio
async def test_qdrant_not_configured_or_not_ingested_is_unavailable():
    with pytest.raises(SearchUnavailable):
        await QdrantKnowledgeBase(url="", embed=fake_embed).search("x", 3)
    with pytest.raises(SearchUnavailable, match="does not exist"):
        await QdrantKnowledgeBase(url="http://q", client=FakeQdrant([], exists=False), embed=fake_embed).search("x", 3)
