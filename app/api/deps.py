"""
Dependency wiring: repositories, lock and services as lazy singletons (built after the lifespan connects Mongo).

Without MongoDB the repositories fall back to in-memory storage (dev only: data is lost on restart).
Tests replace the singletons with `override(...)` or FastAPI's dependency_overrides.
"""

from __future__ import annotations

import logging
import secrets

from fastapi import Header, HTTPException

from app.core.config import settings
from app.database.async_mongodb_service import get_async_mongodb_service
from app.database.journey_repository import InMemoryJourneyRepository, JourneyRepository, MongoJourneyRepository
from app.database.message_repository import InMemoryMessageRepository, MessageRepository, MongoMessageRepository
from app.database.redis_client import get_cache_client
from app.services.companion.companion_service import CompanionService
from app.services.companion.guard import Guard
from app.services.knowledge.search import QdrantKnowledgeBase, TavilyWebSearch
from app.services.companion.recorder import Recorder
from app.services.journey_service import JourneyService
from app.utils.student_lock import RedisStudentLock, StudentLock

logger = logging.getLogger(__name__)

_singletons: dict[str, object] = {}


def _mongo_db():
    mongo = get_async_mongodb_service()
    return mongo.db if mongo.is_connected else None


def get_journey_repository() -> JourneyRepository:
    if "journeys" not in _singletons:
        db = _mongo_db()
        if db is None:
            logger.warning("MongoDB not connected: journeys kept in memory (lost on restart)")
            _singletons["journeys"] = InMemoryJourneyRepository()
        else:
            _singletons["journeys"] = MongoJourneyRepository(db, settings.JOURNEYS_COLLECTION)
    return _singletons["journeys"]  # type: ignore[return-value]


def get_message_repository() -> MessageRepository:
    if "messages" not in _singletons:
        db = _mongo_db()
        if db is None:
            logger.warning("MongoDB not connected: chat messages kept in memory (lost on restart)")
            _singletons["messages"] = InMemoryMessageRepository()
        else:
            _singletons["messages"] = MongoMessageRepository(db, settings.MESSAGES_COLLECTION)
    return _singletons["messages"]  # type: ignore[return-value]


def get_student_lock() -> StudentLock:
    if "lock" not in _singletons:
        _singletons["lock"] = RedisStudentLock(get_cache_client, wait_s=settings.COMPANION_LOCK_WAIT_SECONDS,
                                               ttl_s=settings.COMPANION_LOCK_TTL_SECONDS)
    return _singletons["lock"]  # type: ignore[return-value]


def get_companion_service() -> CompanionService:
    if "companion" not in _singletons:
        journeys, messages, lock = get_journey_repository(), get_message_repository(), get_student_lock()
        _singletons["companion"] = CompanionService(journeys, messages, lock,
                                                    recorder=Recorder(journeys, messages, lock), guard=Guard(),
                                                    kb=QdrantKnowledgeBase(), web=TavilyWebSearch())
    return _singletons["companion"]  # type: ignore[return-value]


def get_journey_service() -> JourneyService:
    if "journey_service" not in _singletons:
        _singletons["journey_service"] = JourneyService(get_journey_repository(), get_message_repository(),
                                                        get_student_lock())
    return _singletons["journey_service"]  # type: ignore[return-value]


def override(**items: object) -> None:
    """Replace singletons (tests): journeys, messages, lock, companion, journey_service."""
    _singletons.update(items)


def reset() -> None:
    _singletons.clear()


async def ensure_indexes() -> None:
    for repo in (get_journey_repository(), get_message_repository()):
        if hasattr(repo, "ensure_indexes"):
            await repo.ensure_indexes()


def verify_internal_key(x_internal_key: str | None = Header(default=None)) -> None:
    """Backend -> AI-Service REST calls carry X-Internal-Key. Without a configured key only dev is open."""
    expected = settings.INTERNAL_API_KEY
    if not expected:
        if settings.APP_ENV == "dev":
            return
        raise HTTPException(status_code=503, detail="INTERNAL_API_KEY not configured")
    if not x_internal_key or not secrets.compare_digest(x_internal_key, expected):
        raise HTTPException(status_code=401, detail="Invalid internal key")
