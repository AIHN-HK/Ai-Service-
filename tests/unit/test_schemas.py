"""
Unit tests for Pydantic schemas.

Tests that:
- ChatMessage, ChatRequest, ChatResponse validate correctly
- Invalid data raises ValidationError
"""

import pytest
from datetime import datetime


class TestChatSchemas:
    """Test chat-related Pydantic models."""

    def test_chat_message_user(self):
        from app.schemas.chat import ChatMessage
        msg = ChatMessage(role="user", content="Xin chào")
        assert msg.role == "user"
        assert msg.content == "Xin chào"
        assert isinstance(msg.timestamp, datetime)

    def test_chat_message_assistant(self):
        from app.schemas.chat import ChatMessage
        msg = ChatMessage(role="assistant", content="Chào bạn!")
        assert msg.role == "assistant"

    def test_chat_message_invalid_role(self):
        from app.schemas.chat import ChatMessage
        with pytest.raises(Exception):  # Pydantic ValidationError
            ChatMessage(role="invalid_role", content="test")

    def test_chat_request_valid(self):
        from app.schemas.chat import ChatRequest
        req = ChatRequest(message="Hello", thread_id="thread-123")
        assert req.message == "Hello"
        assert req.thread_id == "thread-123"

    def test_chat_request_empty_message_rejected(self):
        from app.schemas.chat import ChatRequest
        with pytest.raises(Exception):
            ChatRequest(message="", thread_id="thread-123")

    def test_chat_request_missing_thread_id(self):
        from app.schemas.chat import ChatRequest
        with pytest.raises(Exception):
            ChatRequest(message="Hello")

    def test_chat_response(self):
        from app.schemas.chat import ChatResponse
        resp = ChatResponse(response="Xin chào!", thread_id="t-1")
        assert resp.response == "Xin chào!"
        assert resp.tool_used is None
        assert resp.sources is None

    def test_chat_response_with_sources(self):
        from app.schemas.chat import ChatResponse
        resp = ChatResponse(
            response="Kết quả tìm kiếm",
            thread_id="t-1",
            tool_used="search",
            sources=["https://example.com"]
        )
        assert resp.tool_used == "search"
        assert len(resp.sources) == 1

    def test_chat_context_defaults(self):
        from app.schemas.chat import ChatContext
        ctx = ChatContext()
        assert ctx.history == []
        assert ctx.profile_json is None
        assert ctx.test_json is None

    def test_chat_history(self):
        from app.schemas.chat import ChatHistory, ChatMessage
        msg = ChatMessage(role="user", content="Hi")
        history = ChatHistory(
            session_id="s-1",
            title="Test session",
            updated_at=datetime.now(),
            message_count=1,
            history=[msg]
        )
        assert history.session_id == "s-1"
        assert len(history.history) == 1
