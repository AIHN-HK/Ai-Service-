"""Live: a Backend-like WebSocket client against the app (real agent, in-memory storage): contract frames only."""

import json

from fastapi.testclient import TestClient

from app.api import deps

from ._common import TEST_JSON, build, live


@live
def test_ws_turn_like_backend():
    svc, _ = build(recorder=False)
    deps.override(companion=svc)
    from app.main import app
    client = TestClient(app)
    frames = []
    with client.websocket_connect("/ws/chat/41") as ws:
        ws.send_text(json.dumps({"sessionId": 41, "message": "Chào bạn, em muốn tìm hiểu ngành học.",
                                 "profile_json": {}, "test_json": TEST_JSON, "history": [], "user_id": 7}))
        while True:
            f = ws.receive_json()
            frames.append(f)
            if f["type"] in ("end", "error"):
                break
    deps.reset()
    types = [f["type"] for f in frames]
    print("".join(f.get("content", "") for f in frames))
    assert types[0] == "start" and types[-1] == "end" and set(types) <= {"start", "token", "end"}
    assert sum(len(f.get("content", "")) for f in frames) > 0
    assert all(isinstance(f["content"], str) for f in frames if f["type"] == "token")
