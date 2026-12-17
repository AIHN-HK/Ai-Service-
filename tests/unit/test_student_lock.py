"""Per-student lock: local lock, Redis lock (fake client), fallback when Redis is down."""

import asyncio

import pytest

from app.utils.student_lock import LocalStudentLock, LockTimeout, RedisStudentLock


class FakeRedis:
    def __init__(self):
        self.store = {}

    async def set(self, key, value, nx=False, px=None):
        if nx and key in self.store:
            return None
        self.store[key] = value
        return True

    async def eval(self, script, numkeys, key, token):
        if self.store.get(key) == token:
            del self.store[key]
            return 1
        return 0


@pytest.mark.asyncio
async def test_local_lock_serializes_and_times_out():
    lock = LocalStudentLock(wait_s=0.05)
    order = []

    async def worker(name):
        async with lock.hold("s1", wait_s=1):
            order.append(name)
            await asyncio.sleep(0.01)

    await asyncio.gather(worker("a"), worker("b"))
    assert sorted(order) == ["a", "b"]
    async with lock.hold("s1"):
        with pytest.raises(LockTimeout):
            async with lock.hold("s1"):
                pass
        async with lock.hold("s2"):  # other students are independent
            pass


@pytest.mark.asyncio
async def test_redis_lock_acquire_release_and_timeout():
    redis = FakeRedis()

    async def factory():
        return redis

    lock = RedisStudentLock(factory, wait_s=0.05, poll_s=0.01)
    async with lock.hold("s1"):
        assert "companion:lock:s1" in redis.store
        with pytest.raises(LockTimeout):
            async with lock.hold("s1"):
                pass
    assert redis.store == {}


@pytest.mark.asyncio
async def test_redis_down_falls_back_to_local_lock():
    async def factory():
        raise ConnectionError("down")

    lock = RedisStudentLock(factory, wait_s=0.05)
    async with lock.hold("s1"):
        with pytest.raises(LockTimeout):
            async with lock.hold("s1"):
                pass
