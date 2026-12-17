"""
Token, latency and cost measurement for live scenarios.

Every Runner run reports a UsageRecord (app.services.llm.agents_runtime.report_usage); a scenario collects the
records of each turn (guard + companion while streaming, recorder_slots / recorder_summary in the background).
Prices are USD per 1M tokens (input, cached input, output) from the OpenAI price page; reasoning tokens are
already counted in output tokens. Update PRICES when the models or prices change.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from app.services.llm.agents_runtime import UsageRecord

PRICES: dict[str, tuple[float, float, float]] = {
    "gpt-5.4-mini": (0.75, 0.075, 4.50),
    "gpt-5.4-nano": (0.20, 0.02, 1.25),
    "gpt-4o-mini": (0.15, 0.075, 0.60),
}
TAVILY_USD_PER_SEARCH = 0.008  # basic search = 1 credit (pay as you go); free tier: 1000 credits / month
ROLES = ("guard", "companion", "recorder_slots", "recorder_summary")


def cost_usd(r: UsageRecord) -> float:
    p_in, p_cached, p_out = PRICES.get(r.model, PRICES["gpt-5.4-mini"])
    fresh = max(r.input_tokens - r.cached_tokens, 0)
    return (fresh * p_in + r.cached_tokens * p_cached + r.output_tokens * p_out) / 1_000_000


@dataclass
class TurnMetrics:
    session_no: int
    turn: int
    step: int
    guard: str
    first_token_s: float | None
    total_s: float
    recorder_s: float
    reply_words: int
    tools: list[str]
    web_searches: int
    kb_searches: int
    usage: list[dict] = field(default_factory=list)

    @property
    def llm_usd(self) -> float:
        return sum(u["usd"] for u in self.usage)

    @property
    def usd(self) -> float:
        return self.llm_usd + self.web_searches * TAVILY_USD_PER_SEARCH

    def role(self, name: str, key: str) -> int:
        return sum(u[key] for u in self.usage if u["agent"] == name)

    def to_dict(self) -> dict:
        return asdict(self) | {"llm_usd": round(self.llm_usd, 6), "usd": round(self.usd, 6)}


def usage_dict(r: UsageRecord) -> dict:
    return asdict(r) | {"usd": cost_usd(r)}


def _pct(values: list[float], q: float) -> float:
    v = sorted(values)
    return v[min(len(v) - 1, round(q * (len(v) - 1)))] if v else 0.0


def summary(turns: list[TurnMetrics]) -> dict:
    """Aggregates for the report and the JSON file."""
    first = [t.first_token_s for t in turns if t.first_token_s is not None]
    total = [t.total_s for t in turns]
    rec = [t.recorder_s for t in turns]
    roles = {}
    for name in ROLES:
        rows = [u for t in turns for u in t.usage if u["agent"] == name]
        roles[name] = {
            "runs": len(rows), "requests": sum(u["requests"] for u in rows),
            "input": sum(u["input_tokens"] for u in rows), "cached": sum(u["cached_tokens"] for u in rows),
            "output": sum(u["output_tokens"] for u in rows), "reasoning": sum(u["reasoning_tokens"] for u in rows),
            "usd": sum(u["usd"] for u in rows), "model": rows[0]["model"] if rows else "-",
        }
    n = len(turns) or 1
    web = sum(t.web_searches for t in turns)
    usd = sum(t.usd for t in turns)
    return {
        "turns": len(turns),
        "first_token_s": {"avg": sum(first) / len(first) if first else 0, "p50": _pct(first, .5),
                          "p90": _pct(first, .9), "max": max(first, default=0)},
        "total_s": {"avg": sum(total) / n, "p50": _pct(total, .5), "p90": _pct(total, .9), "max": max(total, default=0)},
        "recorder_s": {"avg": sum(rec) / n, "max": max(rec, default=0)},
        "roles": roles,
        "web_searches": web, "kb_searches": sum(t.kb_searches for t in turns),
        "usd_llm": usd - web * TAVILY_USD_PER_SEARCH, "usd_tavily": web * TAVILY_USD_PER_SEARCH,
        "usd_total": usd, "usd_per_turn": usd / n,
    }


def markdown(turns: list[TurnMetrics], students_turns: int = 60) -> list[str]:
    """Metrics section of the report. `students_turns`: turns one student is expected to chat over the journey."""
    s = summary(turns)
    f, t = s["first_token_s"], s["total_s"]
    L = ["## Đo lường", "",
         f"- **Độ trễ token đầu:** trung bình {f['avg']:.1f}s · p50 {f['p50']:.1f}s · p90 {f['p90']:.1f}s · "
         f"chậm nhất {f['max']:.1f}s",
         f"- **Cả lượt (tới frame end):** trung bình {t['avg']:.1f}s · p90 {t['p90']:.1f}s · chậm nhất {t['max']:.1f}s",
         f"- **Thư ký chạy nền sau lượt:** trung bình {s['recorder_s']['avg']:.1f}s · "
         f"chậm nhất {s['recorder_s']['max']:.1f}s",
         f"- **Tra cứu:** {s['web_searches']} lần web (Tavily) · {s['kb_searches']} lần kho tri thức",
         f"- **Chi phí:** {s['usd_total']:.4f} USD cho {s['turns']} lượt "
         f"(LLM {s['usd_llm']:.4f} + Tavily {s['usd_tavily']:.4f}) · **{s['usd_per_turn']:.4f} USD/lượt** · "
         f"ước tính {students_turns} lượt/học sinh ≈ {s['usd_per_turn'] * students_turns:.2f} USD", "",
         "| Vai trò | Model | Lần chạy | Request | Input | Cached | Output | Reasoning | USD |",
         "|---|---|---|---|---|---|---|---|---|"]
    for name, r in s["roles"].items():
        L.append(f"| {name} | {r['model']} | {r['runs']} | {r['requests']} | {r['input']:,} | {r['cached']:,} | "
                 f"{r['output']:,} | {r['reasoning']:,} | {r['usd']:.4f} |")
    L += ["", "| Buổi.lượt | Bước | Guard | Token đầu | Cả lượt | Thư ký | Từ | Tool | Input agent | Output agent | USD |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in turns:
        ft = f"{m.first_token_s:.1f}s" if m.first_token_s is not None else "-"
        tools = ", ".join(x.split("(")[0] for x in m.tools) or "-"
        L.append(f"| {m.session_no}.{m.turn} | {m.step} | {m.guard} | {ft} | {m.total_s:.1f}s | {m.recorder_s:.1f}s | "
                 f"{m.reply_words} | {tools} | {m.role('companion', 'input_tokens'):,} | "
                 f"{m.role('companion', 'output_tokens'):,} | {m.usd:.4f} |")
    return L + [""]
