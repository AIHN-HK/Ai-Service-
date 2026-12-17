"""
WebSocket chat endpoint, matching the Backend contract (Backend/src/modules/chat/ai.service.ts):

- Backend opens one connection per turn: /ws/chat/{sessionId}, then sends one frame
  {sessionId, message, profile_json, test_json, history[, user_id]}.
- We send only `start`, `token` (content: string), `end`, `error`. Anything else breaks the turn.
- `end` without any non-empty token is a protocol error for Backend, so an empty reply becomes `error`.
- Backend cuts after 30 s without a frame: while the agent is busy (waiting for the student lock,
  calling tools) we send an empty `token` every few seconds as a keepalive.
- When the agent calls a tool we send an empty `token` carrying the tool's name in `tool`. Backend ignores
  fields it does not know, so this does not change the contract. Arguments are never sent.
- Cancel = Backend closes the socket: the turn task is cancelled and nothing of the turn is saved.
  `POST /api/v1/chat/cancel` (Redis Pub/Sub) cancels across workers through `running_tasks`.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from collections.abc import AsyncIterator

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import ValidationError
from starlette.websockets import WebSocketState

from app.api.deps import get_companion_service
from app.api.v1.chat.routes import running_tasks
from app.core.config import settings
from app.middleware.circuit_breaker import get_circuit_breaker
from app.middleware.rate_limit import get_rate_limiter
from app.middleware.request_queue import llm_semaphore
from app.schemas.chat import ChatFrame
from app.services.companion.companion_service import EmptyReplyError, TurnRequest
from app.services.llm.agents_runtime import ToolCalled
from app.utils.student_lock import LockTimeout

logger = logging.getLogger(__name__)
router = APIRouter()

CIRCUIT_ID = "openai"
FIRST_FRAME_TIMEOUT_S = 15

# Error texts (Backend shows its own message; these are for logs and manual clients)
ERR_BAD_FRAME = "Yêu cầu không hợp lệ."
ERR_TOO_LONG = "Tin nhắn quá dài."
ERR_RATE = "Quá nhiều yêu cầu. Vui lòng thử lại sau."
ERR_BUSY = "Hệ thống đang bận, vui lòng thử lại sau."
ERR_STUDENT_BUSY = "Lượt trò chuyện trước của bạn chưa xong, vui lòng thử lại sau."
ERR_FAILED = "Đã xảy ra lỗi khi xử lý. Vui lòng thử lại."


class TurnFailed(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


async def _send(ws: WebSocket, frame: dict) -> None:
    await ws.send_text(json.dumps(frame, ensure_ascii=False))


async def _read_frame(ws: WebSocket, path_session_id: str) -> ChatFrame:
    raw = await asyncio.wait_for(ws.receive_text(), timeout=FIRST_FRAME_TIMEOUT_S)
    try:
        frame = ChatFrame.model_validate(json.loads(raw))
    except (json.JSONDecodeError, ValidationError) as e:
        raise TurnFailed(ERR_BAD_FRAME) from e
    if str(frame.sessionId) != path_session_id:
        raise TurnFailed(ERR_BAD_FRAME)
    if len(frame.message) > settings.MAX_MESSAGE_LENGTH:
        raise TurnFailed(ERR_TOO_LONG)
    return frame


async def _with_heartbeat(stream: AsyncIterator[str | ToolCalled],
                          interval: float) -> AsyncIterator[str | ToolCalled | None]:
    """Yield the stream's items; yield None when nothing came for `interval` seconds."""
    it = stream.__aiter__()
    pending: asyncio.Future | None = None
    try:
        while True:
            if pending is None:
                pending = asyncio.ensure_future(it.__anext__())
            done, _ = await asyncio.wait({pending}, timeout=interval)
            if not done:
                yield None
                continue
            try:
                item = pending.result()
            except StopAsyncIteration:
                return
            finally:
                pending = None
            yield item
    finally:
        if pending is not None and not pending.done():
            pending.cancel()
            with contextlib.suppress(BaseException):
                await pending


async def _run_turn(ws: WebSocket, req: TurnRequest) -> None:
    """Stream one turn to the socket: token frames then `end`, or raise TurnFailed."""
    service = get_companion_service()
    cb = get_circuit_breaker()
    try:
        async with llm_semaphore():
            sent = 0
            async with contextlib.aclosing(service.stream_turn(req)) as stream, \
                    contextlib.aclosing(_with_heartbeat(stream, settings.COMPANION_HEARTBEAT_SECONDS)) as beats:
                async for delta in beats:
                    if delta is None:
                        await _send(ws, {"type": "token", "content": ""})
                    elif isinstance(delta, ToolCalled):
                        await _send(ws, {"type": "token", "content": "", "tool": delta.name})
                    elif delta:
                        sent += len(delta)
                        await _send(ws, {"type": "token", "content": delta})
            if not sent:
                raise EmptyReplyError(req.student_key)
        await cb.record_success(CIRCUIT_ID)
        await _send(ws, {"type": "end"})
    except HTTPException as e:  # llm_semaphore queue timeout
        raise TurnFailed(ERR_BUSY) from e
    except LockTimeout as e:
        raise TurnFailed(ERR_STUDENT_BUSY) from e
    except EmptyReplyError as e:
        logger.warning("Empty reply: %s", req.student_key)
        raise TurnFailed(ERR_FAILED) from e
    except (asyncio.CancelledError, WebSocketDisconnect):
        raise
    except Exception as e:
        await cb.record_failure(CIRCUIT_ID)
        logger.error("Turn failed for %s: %s", req.student_key, e, exc_info=True)
        raise TurnFailed(ERR_FAILED) from e


async def _wait_disconnect(ws: WebSocket) -> None:
    """Return when the client closes the socket (Backend sends nothing else during a turn)."""
    while True:
        msg = await ws.receive()
        if msg["type"] == "websocket.disconnect":
            return


@router.websocket("/chat/{session_id}")
async def websocket_chat(websocket: WebSocket, session_id: str):
    await websocket.accept()
    turn_task: asyncio.Task | None = None
    watcher: asyncio.Task | None = None
    try:
        try:
            frame = await _read_frame(websocket, session_id)
        except asyncio.TimeoutError:
            raise TurnFailed(ERR_BAD_FRAME)

        student_key = frame.student_key()
        allowed, _ = await get_rate_limiter().is_allowed(student_key)
        if not allowed:
            raise TurnFailed(ERR_RATE)
        if await get_circuit_breaker().is_open(CIRCUIT_ID):
            raise TurnFailed(ERR_BUSY)

        await _send(websocket, {"type": "start"})
        req = TurnRequest(student_key=student_key, chat_session_id=frame.sessionId, text=frame.message,
                          profile_json=frame.profile_json, test_json=frame.test_json)
        turn_task = asyncio.create_task(_run_turn(websocket, req), name=f"turn:{session_id}")
        running_tasks[session_id] = turn_task
        watcher = asyncio.create_task(_wait_disconnect(websocket), name=f"watch:{session_id}")
        done, _ = await asyncio.wait({turn_task, watcher}, return_when=asyncio.FIRST_COMPLETED)

        if turn_task not in done:  # client went away: cancel the turn, save nothing
            logger.info("WebSocket closed by client during turn: session %s", session_id)
            turn_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await turn_task
            return
        try:
            turn_task.result()
        except asyncio.CancelledError:  # cancelled via POST /chat/cancel
            logger.info("Turn cancelled: session %s", session_id)
    except TurnFailed as e:
        with contextlib.suppress(Exception):
            await _send(websocket, {"type": "error", "content": e.message})
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected: session %s", session_id)
    except Exception as e:
        logger.error("WebSocket error: %s", e, exc_info=True)
        with contextlib.suppress(Exception):
            await _send(websocket, {"type": "error", "content": ERR_FAILED})
    finally:
        running_tasks.pop(session_id, None)
        for task in (watcher, turn_task):
            if task is not None and not task.done():
                task.cancel()
                with contextlib.suppress(BaseException):
                    await task
        if websocket.client_state == WebSocketState.CONNECTED:
            with contextlib.suppress(Exception):
                await websocket.close()
