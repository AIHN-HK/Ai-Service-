"""Stored chat messages (AI-Service keeps the chat history, one record per message)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Role = Literal["student", "agent"]


class StoredMessage(BaseModel):
    student_key: str
    chat_session_id: int  # Backend sessionId
    session_no: int  # counselling session (buổi)
    turn: int
    role: Role
    content: str
    tools: list[str] = Field(default_factory=list)
    created_at: datetime
