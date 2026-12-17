"""
OpenAI Agents SDK setup: API key, tracing off, model settings by model family, and thin runners
that the companion uses (so tests can swap them for fakes without an LLM).
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Any, Protocol

from agents import Agent, ModelSettings, Runner, set_default_openai_key, set_tracing_disabled
from openai.types.responses import ResponseTextDeltaEvent
from openai.types.shared import Reasoning

from app.core.config import settings

logger = logging.getLogger(__name__)

_ready = False


def setup() -> None:
    """Once per process: SDK key and no tracing (student data is not sent to the trace dashboard)."""
    global _ready
    if _ready:
        return
    if settings.OPENAI_API_KEY:
        set_default_openai_key(settings.OPENAI_API_KEY, use_for_tracing=False)
    set_tracing_disabled(True)
    _ready = True


def is_reasoning(model: str) -> bool:
    return model.startswith(("gpt-5", "o1", "o3", "o4"))


def model_settings(model: str, temperature: float, effort: str | None = None) -> ModelSettings:
    """Reasoning models take temperature only with effort "none" (the API rejects it otherwise)."""
    if is_reasoning(model):
        effort = effort or settings.COMPANION_REASONING_EFFORT
        if effort == "none":
            return ModelSettings(reasoning=Reasoning(effort=effort), temperature=temperature)
        return ModelSettings(reasoning=Reasoning(effort=effort))
    return ModelSettings(temperature=temperature)


# ------------------------------------------------------------------ token usage


@dataclass
class UsageRecord:
    """Tokens of one Runner run (an agent may make several model requests in a run, e.g. around tool calls)."""

    agent: str
    model: str
    requests: int
    input_tokens: int
    cached_tokens: int
    output_tokens: int
    reasoning_tokens: int


_usage_listeners: list[Callable[[UsageRecord], None]] = []


def add_usage_listener(fn: Callable[[UsageRecord], None]) -> Callable[[], None]:
    """Register a callback for every finished run (tests, eval scripts). Returns a function that removes it."""
    _usage_listeners.append(fn)
    return lambda: _usage_listeners.remove(fn) if fn in _usage_listeners else None


def report_usage(agent: Agent, usage: Any) -> None:
    try:
        rec = UsageRecord(
            agent=agent.name, model=str(agent.model), requests=usage.requests, input_tokens=usage.input_tokens,
            cached_tokens=getattr(usage.input_tokens_details, "cached_tokens", 0) or 0,
            output_tokens=usage.output_tokens,
            reasoning_tokens=getattr(usage.output_tokens_details, "reasoning_tokens", 0) or 0)
    except AttributeError:
        return
    logger.info("LLM usage %s (%s): %d req, in %d (cached %d), out %d (reasoning %d)", rec.agent, rec.model,
                rec.requests, rec.input_tokens, rec.cached_tokens, rec.output_tokens, rec.reasoning_tokens)
    for fn in list(_usage_listeners):
        fn(rec)


# ------------------------------------------------------------------ streaming a turn


@dataclass
class TextDelta:
    text: str


@dataclass
class ToolCalled:
    name: str
    arguments: str


StreamEvent = TextDelta | ToolCalled


class AgentStreamer(Protocol):
    def stream(self, agent: Agent, items: list[dict], context: Any, max_turns: int) -> AsyncIterator[StreamEvent]: ...


class SdkStreamer:
    """Runs the agent with Runner.run_streamed and yields text deltas and tool calls."""

    async def stream(self, agent: Agent, items: list[dict], context: Any,
                     max_turns: int) -> AsyncIterator[StreamEvent]:
        run = Runner.run_streamed(agent, input=items, context=context, max_turns=max_turns)
        try:
            async for ev in run.stream_events():
                if ev.type == "raw_response_event" and isinstance(ev.data, ResponseTextDeltaEvent):
                    if ev.data.delta:
                        yield TextDelta(ev.data.delta)
                elif ev.type == "run_item_stream_event" and ev.name == "tool_called":
                    raw = ev.item.raw_item
                    yield ToolCalled(getattr(raw, "name", "?"), getattr(raw, "arguments", "") or "")
        finally:
            run.cancel()
            report_usage(agent, run.context_wrapper.usage)


# ------------------------------------------------------------------ structured background calls


class StructuredRunner(Protocol):
    async def run(self, agent: Agent, prompt: str) -> Any: ...


class SdkRunner:
    async def run(self, agent: Agent, prompt: str) -> Any:
        result = await Runner.run(agent, prompt)
        report_usage(agent, result.context_wrapper.usage)
        return result.final_output
