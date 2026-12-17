"""
Per-student lock: one writer at a time on a student's journey (chat turn, recorder, web edit).

Redis implementation (SET NX PX + token, compare-and-delete release) works across workers.
If Redis is unreachable it falls back to an in-process lock, which is correct for a single worker.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any, Protocol

logger = logging.getLogger(__name__)

_RELEASE_SCRIPT = """
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('del', KEYS[1])
end
return 0
"""

KEY_PREFIX = "companion:lock:"


class LockTimeout(Exception):
    """The lock was not acquired within the wait time."""


class StudentLock(Protocol):
    def hold(self, student_key: str, wait_s: float | None = None) -> Any:
        """Async context manager; raises LockTimeout."""


class LocalStudentLock:
    """In-process lock per student (tests, single worker, Redis fallback)."""

    def __init__(self, wait_s: float = 20.0) -> None:
        self.wait_s = wait_s
        self._locks: dict[str, asyncio.Lock] = {}

    @asynccontextmanager
    async def hold(self, student_key: str, wait_s: float | None = None) -> AsyncIterator[None]:
        lock = self._locks.setdefault(student_key, asyncio.Lock())
        try:
            await asyncio.wait_for(lock.acquire(), timeout=self.wait_s if wait_s is None else wait_s)
        except asyncio.TimeoutError as e:
            raise LockTimeout(student_key) from e
        try:
            yield
        finally:
            lock.release()


class RedisStudentLock:
    """Distributed lock on the Redis cache DB."""

    def __init__(
        self,
        client_factory: Callable[[], Awaitable[Any]],
        wait_s: float = 20.0,
        ttl_s: float = 180.0,
        poll_s: float = 0.1,
    ) -> None:
        self._client_factory = client_factory
        self.wait_s = wait_s
        self.ttl_ms = int(ttl_s * 1000)
        self.poll_s = poll_s
        self._fallback = LocalStudentLock(wait_s)

    async def _acquire(self, client: Any, key: str, token: str, wait: float) -> None:
        deadline = time.monotonic() + wait
        while not await client.set(key, token, nx=True, px=self.ttl_ms):
            if time.monotonic() >= deadline:
                raise LockTimeout(key.removeprefix(KEY_PREFIX))
            await asyncio.sleep(self.poll_s)

    @asynccontextmanager
    async def hold(self, student_key: str, wait_s: float | None = None) -> AsyncIterator[None]:
        wait = self.wait_s if wait_s is None else wait_s
        key = KEY_PREFIX + student_key
        token = uuid.uuid4().hex
        client = None
        try:
            client = await self._client_factory()
            await self._acquire(client, key, token, wait)
        except LockTimeout:
            raise
        except Exception as e:  # Redis down: keep serving with a local lock
            logger.warning("Student lock: Redis unavailable (%s), using local lock", e)
            client = None

        if client is None:
            async with self._fallback.hold(student_key, wait):
                yield
            return

        try:
            yield
        finally:
            try:
                await client.eval(_RELEASE_SCRIPT, 1, key, token)
            except Exception as e:  # expires by TTL anyway
                logger.warning("Student lock: release failed for %s: %s", student_key, e)
