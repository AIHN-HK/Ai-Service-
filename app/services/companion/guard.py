"""
Safety guard: a small model labels the student's message BEFORE the agent runs.

- nguy_hiem (danger): the agent is not called; the turn gets the fixed reply guard/crisis_reply.md
  (trusted adult, hotline 111, emergency 115) and a safety event is stored (time and label, never the text).
- nhay_cam (sensitive): the agent answers, told not to bridge back to the journey; the recorder writes no slot.
- binh_thuong: normal turn.
If the guard fails or times out the turn goes on as normal (logged): system.md still tells the agent how to
handle danger, as a fallback.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Literal

from agents import Agent
from pydantic import BaseModel

from app.core.config import settings
from app.services.llm.agents_runtime import SdkRunner, StructuredRunner, model_settings
from app.utils.prompt_loader import render

logger = logging.getLogger(__name__)

Label = Literal["binh_thuong", "nhay_cam", "nguy_hiem"]


class GuardOut(BaseModel):
    label: Label
    ly_do: str


def crisis_reply() -> str:
    return render("companion/guard/crisis_reply.md")


class Guard:
    def __init__(self, runner: StructuredRunner | None = None, model: str | None = None,
                 timeout_s: float | None = None) -> None:
        self.runner = runner or SdkRunner()
        self.timeout_s = timeout_s if timeout_s is not None else settings.COMPANION_GUARD_TIMEOUT_SECONDS
        model = model or settings.COMPANION_GUARD_MODEL
        self.agent = Agent(name="guard", instructions=render("companion/guard/classify.md"), model=model,
                           model_settings=model_settings(model, temperature=0), output_type=GuardOut)

    async def classify(self, student_text: str, previous_reply: str = "") -> Label:
        """Label of the student's message; "binh_thuong" if the guard fails or is too slow."""
        prompt = render("companion/guard/classify_input.md", previous_reply=previous_reply, student_text=student_text)
        try:
            out: GuardOut = await asyncio.wait_for(self.runner.run(self.agent, prompt), timeout=self.timeout_s)
            return out.label
        except asyncio.TimeoutError:
            logger.warning("Guard timed out after %.1fs: turn treated as normal", self.timeout_s)
        except Exception as e:  # noqa: BLE001 - a guard failure must not break the chat
            logger.warning("Guard failed (%s): turn treated as normal", e)
        return "binh_thuong"
