"""
Search backends behind the agent's lookup tools (search_knowledge, search_web).

- QdrantKnowledgeBase: vector search in the collection the ETL-Service writes
  (knowledge-ingestion-service/app/database/qdrant.py). Payload: content, title, status, category, tags,
  source_type, doc_id, chunk_id, chunk_index (no `source` any more, so Hit.source is usually empty: use title).
  Only points with status == "published" are read (Qdrant filter + a check here); drafts may hold real student
  data. The query is embedded with the same model as the ETL (text-embedding-3-small, 1536 dims).
- TavilyWebSearch: Tavily REST API (https://api.tavily.com/search) over httpx; no extra package.

Both raise SearchUnavailable when not configured or unreachable, so the tool can tell the agent to fall back
instead of guessing. Data only: wording sent to the agent is in prompts/companion/tools/.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

TAVILY_URL = "https://api.tavily.com/search"
PUBLISHED = "published"  # ETL document status; only published chunks may reach the agent


class SearchUnavailable(Exception):
    """The backend is not configured, unreachable or returned an error."""


@dataclass
class Hit:
    title: str
    source: str  # file path / document name for the knowledge base, URL for the web
    content: str
    score: float | None = None
    date: str = ""  # web only, when the page gives one


class KnowledgeBase(Protocol):
    async def search(self, query: str, limit: int) -> list[Hit]: ...


class WebSearch(Protocol):
    async def search(self, query: str, limit: int) -> list[Hit]: ...


# ------------------------------------------------------------------ knowledge base (Qdrant)


class QdrantKnowledgeBase:
    def __init__(self, url: str | None = None, api_key: str | None = None, collection: str | None = None,
                 min_score: float | None = None, client: Any = None,
                 embed: Callable[[str], Awaitable[list[float]]] | None = None) -> None:
        self.url = settings.KNOWLEDGE_QDRANT_URL if url is None else url
        self.api_key = settings.KNOWLEDGE_QDRANT_API_KEY if api_key is None else api_key
        self.collection = collection or settings.KNOWLEDGE_QDRANT_COLLECTION
        self.min_score = settings.KNOWLEDGE_MIN_SCORE if min_score is None else min_score
        self._client = client
        self._embed = embed or _openai_embed

    def _get_client(self) -> Any:
        if self._client is None:
            if not self.url:
                raise SearchUnavailable("KNOWLEDGE_QDRANT_URL is not set")
            from qdrant_client import AsyncQdrantClient
            self._client = AsyncQdrantClient(url=self.url, api_key=self.api_key or None, timeout=10)
        return self._client

    async def search(self, query: str, limit: int) -> list[Hit]:
        client = self._get_client()
        try:
            if not await client.collection_exists(self.collection):
                raise SearchUnavailable(f"collection '{self.collection}' does not exist (ETL has not ingested yet)")
            vector = await self._embed(query)
            res = await client.query_points(collection_name=self.collection, query=vector, limit=limit,
                                            query_filter=_published_only(), with_payload=True)
        except SearchUnavailable:
            raise
        except Exception as e:  # network, auth, wrong vector size...
            raise SearchUnavailable(f"qdrant: {e}") from e
        hits = []
        for p in res.points:
            payload = p.payload or {}
            if payload.get("status") != PUBLISHED:  # drafts may hold real student data: never let one through
                continue
            content = (payload.get("content") or "").strip()
            if not content or (p.score is not None and p.score < self.min_score):
                continue
            hits.append(Hit(title=payload.get("title") or "", source=payload.get("source") or "",
                            content=content, score=p.score))
        return hits


def _published_only() -> Any:
    from qdrant_client import models
    return models.Filter(must=[models.FieldCondition(key="status", match=models.MatchValue(value=PUBLISHED))])


async def _openai_embed(text: str) -> list[float]:
    from openai import AsyncOpenAI
    if not settings.OPENAI_API_KEY:
        raise SearchUnavailable("OPENAI_API_KEY is not set")
    client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
    try:
        res = await client.embeddings.create(model=settings.OPENAI_EMBEDDING_MODEL, input=text)
    except Exception as e:
        raise SearchUnavailable(f"embedding: {e}") from e
    return res.data[0].embedding


# ------------------------------------------------------------------ web (Tavily)


class TavilyWebSearch:
    def __init__(self, api_key: str | None = None, depth: str | None = None, timeout: float | None = None,
                 transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.api_key = settings.TAVILY_API_KEY if api_key is None else api_key
        self.depth = depth or settings.SEARCH_DEPTH
        self.timeout = timeout or settings.SEARCH_TIMEOUT
        self._transport = transport  # tests: httpx.MockTransport

    async def search(self, query: str, limit: int) -> list[Hit]:
        if not self.api_key:
            raise SearchUnavailable("TAVILY_API_KEY is not set")
        body = {"query": query, "search_depth": self.depth, "max_results": limit, "include_answer": False,
                "include_raw_content": False, "include_images": False}
        try:
            async with httpx.AsyncClient(timeout=self.timeout, transport=self._transport) as client:
                r = await client.post(TAVILY_URL, json=body, headers={"Authorization": f"Bearer {self.api_key}"})
                r.raise_for_status()
                data = r.json()
        except (httpx.HTTPError, ValueError) as e:
            raise SearchUnavailable(f"tavily: {e}") from e
        return [Hit(title=(x.get("title") or "").strip(), source=x.get("url") or "", content=(x.get("content") or "").strip(),
                    score=x.get("score"), date=x.get("published_date") or "")
                for x in data.get("results", []) if (x.get("content") or "").strip()]
