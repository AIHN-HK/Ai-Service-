"""WebSocket contract with Backend: only start/token/end/error, one turn per connection, cancel on close."""

import asyncio
import json
from contextlib import asynccontextmanager

import pytest
from fastapi.testclient import TestClient

from app.api import deps
from app.api.v1.chat import websocket as ws_mod
from app.services.companion.companion_service import EmptyReplyError
from app.services.llm.agents_runtime import ToolCalled
from app.utils.student_lock import LockTimeout

ALLOWED = {"start", "token", "end", "error"}


class FakeCompanion:
    def __init__(self, deltas=("Chào ", "bạn."), error=None, delay=0.0, gate=None):
        self.deltas, self.error, self.delay = deltas, error, delay
        self.requests, self.cancelled = [], False

    async def stream_turn(self, req):
        self.requests.append(req)
        try:
            for d in self.deltas:
                if self.delay:
                    await asyncio.sleep(self.delay)
                yield d
            if self.error:
                raise self.error
        except asyncio.CancelledError:
            self.cancelled = True
            raise


class AllowAll:
    async def is_allowed(self, key):
        return True, 99


class ClosedBreaker:
    def __init__(self):
        self.failures = 0

    async def is_open(self, key):
        return False

    async def record_success(self, key):
        pass

    async def record_failure(self, key):
        self.failures += 1


@asynccontextmanager
async def no_queue(websocket=None):
    yield


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(ws_mod, "get_rate_limiter", lambda: AllowAll())
    breaker = ClosedBreaker()
    monkeypatch.setattr(ws_mod, "get_circuit_breaker", lambda: breaker)
    monkeypatch.setattr(ws_mod, "llm_semaphore", no_queue)
    from app.main import app
    yield TestClient(app)
    deps.reset()


def frame(session_id=12, message="Em chào anh", **kw):
    return json.dumps({"sessionId": session_id, "message": message, "profile_json": {}, "test_json": {},
                       "history": [], **kw})


def run(client, companion, payload, path="/ws/chat/12"):
    deps.override(companion=companion)
    frames = []
    with client.websocket_connect(path) as ws:
        ws.send_text(payload)
        while True:
            f = ws.receive_json()
            frames.append(f)
            if f["type"] in ("end", "error"):
                break
    assert all(f["type"] in ALLOWED for f in frames)
    return frames


def test_normal_turn(client):
    comp = FakeCompanion()
    frames = run(client, comp, frame(user_id=5))
    assert frames == [{"type": "start"}, {"type": "token", "content": "Chào "}, {"type": "token", "content": "bạn."},
                      {"type": "end"}]
    r = comp.requests[0]
    assert (r.student_key, r.chat_session_id, r.text) == ("user-5", 12, "Em chào anh")


def test_tool_call_is_an_empty_token_with_its_name_only(client):
    comp = FakeCompanion(deltas=(ToolCalled("search_web", '{"query": "riêng tư"}'), "Xong."))
    assert run(client, comp, frame())[1:3] == [{"type": "token", "content": "", "tool": "search_web"},
                                               {"type": "token", "content": "Xong."}]


def test_tool_calls_alone_are_an_empty_reply(client):
    assert run(client, FakeCompanion(deltas=(ToolCalled("read_journey", "{}"),)), frame())[-1]["type"] == "error"


def test_without_user_id_student_is_keyed_by_session(client):
    comp = FakeCompanion()
    run(client, comp, frame())
    assert comp.requests[0].student_key == "session-12"


@pytest.mark.parametrize("payload", ["not json", json.dumps({"message": "x"}), frame(session_id=99),
                                     frame(message="")])
def test_bad_frames_get_error(client, payload):
    comp = FakeCompanion()
    assert run(client, comp, payload)[-1]["type"] == "error" and comp.requests == []


def test_empty_reply_is_error_not_end(client):
    frames = run(client, FakeCompanion(deltas=("",)), frame())
    assert [f["type"] for f in frames] == ["start", "error"]


@pytest.mark.parametrize("err", [RuntimeError("llm down"), LockTimeout("user-1"), EmptyReplyError("x")])
def test_failures_become_error_frame(client, err):
    frames = run(client, FakeCompanion(deltas=("a",), error=err), frame())
    assert [f["type"] for f in frames] == ["start", "token", "error"]


def test_heartbeat_sends_empty_tokens_while_busy(client, monkeypatch):
    monkeypatch.setattr(ws_mod.settings, "COMPANION_HEARTBEAT_SECONDS", 0.02)
    frames = run(client, FakeCompanion(deltas=("x",), delay=0.1), frame())
    assert frames[0] == {"type": "start"} and frames[-1] == {"type": "end"}
    assert {"type": "token", "content": ""} in frames and {"type": "token", "content": "x"} in frames


def test_client_close_cancels_turn(client):
    comp = FakeCompanion(deltas=("a",) * 50, delay=0.05)
    deps.override(companion=comp)
    with client.websocket_connect("/ws/chat/12") as ws:
        ws.send_text(frame())
        assert ws.receive_json() == {"type": "start"}
        assert ws.receive_json()["type"] == "token"
    for _ in range(50):
        if comp.cancelled:
            break
        import time
        time.sleep(0.02)
    assert comp.cancelled
