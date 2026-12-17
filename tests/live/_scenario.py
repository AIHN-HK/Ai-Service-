"""
End-to-end scenario runner for live tests: a student chats over several days and saves forms on the web
(through JourneyService, like Backend would), while the runner keeps a transcript and a list of checks.

Checks are behaviour expectations. `hard=True` ones are business invariants (the test fails if one fails);
the others are judged on LLM wording and only reported. The report is written to tests/live/reports/.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from app.schemas.journey import Journey
from app.services.companion.companion_service import TurnOutcome, TurnRequest
from app.services.companion.progress import steps_view
from app.services.journey_service import JourneyService
from app.services.llm.agents_runtime import UsageRecord, add_usage_listener

from . import _metrics
from ._common import T0, TEST_JSON, RecordingKB, build

REPORTS = Path(__file__).parent / "reports"


@dataclass
class Check:
    name: str
    ok: bool
    detail: str = ""
    hard: bool = False


def asks(reply: str) -> bool:
    return "?" in reply


def has_any(text: str, *words: str) -> bool:
    t = text.casefold()
    return any(w.casefold() in t for w in words)


def made_up_numbers(reply: str) -> list[str]:
    """Salary/cutoff-like numbers the agent states (it must not invent them)."""
    return re.findall(r"\d+(?:[.,]\d+)?\s*(?:triệu|tr\b|điểm|đ\b|usd)", reply, flags=re.I)


class Scenario:
    def __init__(self, key: str, title: str, start: datetime = T0, test_json: dict | None = TEST_JSON) -> None:
        self.svc, self.bg = build()
        self.kb = RecordingKB(self.svc.kb)
        self.svc.kb = self.kb
        self.kb_turns: list[list] = []  # per turn: [(query, [(score, title)])]
        self.test_json = test_json
        self.metrics: list[_metrics.TurnMetrics] = []
        self._usage: list[UsageRecord] = []
        self._stop_usage = add_usage_listener(self._usage.append)
        self.web = JourneyService(self.svc.journeys, self.svc.messages, self.svc.lock)
        self.key, self.title, self.now, self.chat_id = key, title, start, 1
        self.lines: list[str] = [f"# {title}", ""]
        self.checks: list[Check] = []
        self.turns: list[TurnOutcome] = []

    # ------------------------------------------------------------- actions

    def day(self, n: int, label: str, hour_utc: int = 12) -> None:
        """Jump to day n (0 = first day) at `hour_utc` (12 UTC = 19:00 Vietnam)."""
        self.now = T0.replace(hour=hour_utc) + timedelta(days=n)
        self.lines += ["", f"## Ngày {n + 1}: {label}", ""]

    async def say(self, text: str, gap: timedelta = timedelta(minutes=2), chat_id: int | None = None) -> TurnOutcome:
        self.now += gap
        if chat_id is not None:
            self.chat_id = chat_id
        self._usage.clear()
        n_kb = len(self.kb.calls)
        out = await self.svc.turn(TurnRequest(student_key=self.key, chat_session_id=self.chat_id, text=text,
                                              now=self.now, test_json=self.test_json))
        t0 = time.perf_counter()
        rec = await self.bg.drain()
        recorder_s = time.perf_counter() - t0
        self.turns.append(out)
        self.kb_turns.append(self.kb.calls[n_kb:])
        self.metrics.append(_metrics.TurnMetrics(
            session_no=out.session_no, turn=out.turn, step=out.step, guard=out.guard,
            first_token_s=out.first_token_s, total_s=out.total_s, recorder_s=recorder_s,
            reply_words=len(out.reply.split()), tools=list(out.tools),
            web_searches=sum(t.startswith("search_web") for t in out.tools),
            kb_searches=sum(t.startswith("search_knowledge") for t in out.tools),
            usage=[_metrics.usage_dict(u) for u in self._usage]))
        meta = f"buổi {out.session_no} · lượt {out.turn} · bước {out.step} · guard `{out.guard}`"
        if out.first_token_s is not None:
            meta += f" · {out.first_token_s:.1f}s"
        meta += f" · ${self.metrics[-1].usd:.4f}"
        self.lines += [f"**HS:** {text}", ""]
        for e in out.events:
            self.lines.append(f"> ⚙ {e}")
        for t in out.tools:
            self.lines.append(f"> 🔧 `{t[:200]}`")
        for q, hits in self.kb_turns[-1]:
            self.lines.append(f"> 📚 `{q}` → {', '.join(f'{s} {t}' for s, t in hits) or 'không có'}")
        for r in rec:
            if r is not None and (r.written or r.new_appointments):
                self.lines.append(f"> 📝 thư ký: {'; '.join(r.written) or '-'}"
                                  f"{' · hẹn mới ' + str(r.new_appointments) if r.new_appointments else ''}")
        self.lines += [f"**AI** ({meta}): {out.reply}", ""]
        print(f"\n[{meta}]\nHS: {text}\nAI: {out.reply}")
        return out

    async def journey(self) -> Journey:
        return await self.svc.journeys.get(self.key)

    async def web_save(self, label: str, call) -> Journey:
        """Save on the journey page: `call(revision)` returns the service coroutine."""
        j = await self.journey()
        j = await call(j.revision)
        self.lines += [f"> 🌐 **Web:** {label}", ""]
        return j

    def kb_hit(self, *docs: str) -> bool:
        """The last turn's knowledge-base results include a document whose title contains one of `docs`."""
        return any(d.casefold() in t.casefold() for _, hits in self.kb_turns[-1] for _, t in hits for d in docs)

    def check(self, name: str, ok: bool, detail: str = "", hard: bool = False) -> None:
        self.checks.append(Check(name, bool(ok), detail, hard))
        print(f"  {'✅' if ok else '❌'}{' [cứng]' if hard else ''} {name}{' - ' + detail if detail else ''}")

    def note(self, text: str) -> None:
        self.lines += [f"_{text}_", ""]

    # ------------------------------------------------------------- report

    async def report(self, filename: str) -> Path:
        j = await self.journey()
        L = self.lines + ["", "## Hồ sơ cuối", ""]
        L.append(f"- Bước hiện tại: {j.current_step}")
        for s in steps_view(j):
            L.append(f"- Bước {s['step']} {s['label']}: {s['status_label']}"
                     f"{' · thiếu: ' + '; '.join(s['missing']) if s['missing'] else ''}")
        L += ["", "**Ô bước 1:**"]
        for k, items in j.slots.items():
            for i in items:
                L.append(f"- `{k}`: {i.text}{' «' + i.quote + '»' if i.quote else ''}{' (HS sửa)' if i.edited else ''}")
        L += ["", "**Rổ nghề:**"]
        for c in j.basket:
            L.append(f"- {c.name} ({'trên bản đồ' if c.on_map else 'ngoài bản đồ'}) · lý do: {c.ly_do_chon or '-'} · "
                     f"biểu mẫu {c.filled()}/11 · lợi thế: {c.bieu_mau.get('loi_the_voi_toi', '-')} · "
                     f"khó khăn: {c.bieu_mau.get('kho_khan_voi_toi', '-')}")
        d = j.quyet_dinh
        L += ["", f"**Quyết định:** {f'{d.nghe}, {d.truong} ({d.source})' if d else '-'}",
              f"**Kế hoạch:** {len(j.plan.rows)} hoạt động, {sum(r.is_smart() for r in j.plan.rows)} đủ SMART",
              f"**Việc hẹn:** {[(a.id, a.text, a.by, a.done) for a in j.appointments]}",
              f"**Cờ an toàn:** {[(e.session_no, e.turn, e.label) for e in j.safety_events]}",
              f"**Buổi:** {[(s.no, s.turns) for s in j.sessions]}", ""]
        times = [t.first_token_s for t in self.turns if t.first_token_s is not None]
        passed = sum(c.ok for c in self.checks)
        L += ["## Kết quả kiểm tra", "", f"**{passed}/{len(self.checks)} đạt** · {len(self.turns)} lượt · "
              f"token đầu trung bình {sum(times) / len(times):.1f}s, chậm nhất {max(times):.1f}s", "",
              "| | Tiêu chí | Loại | Chi tiết |", "|---|---|---|---|"]
        for c in self.checks:
            L.append(f"| {'✅' if c.ok else '❌'} | {c.name} | {'cứng' if c.hard else 'văn phong'} | {c.detail} |")
        if self.metrics:
            L += [""] + _metrics.markdown(self.metrics)
        REPORTS.mkdir(exist_ok=True)
        path = REPORTS / filename
        path.write_text("\n".join(L) + "\n", encoding="utf-8")
        self._stop_usage()
        if self.metrics:
            data = {"scenario": self.key, "title": self.title, "summary": _metrics.summary(self.metrics),
                    "checks": [c.__dict__ for c in self.checks], "turns": [m.to_dict() for m in self.metrics]}
            path.with_suffix(".json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n{passed}/{len(self.checks)} checks passed -> {path}")
        return path

    def hard_failures(self) -> list[str]:
        return [c.name for c in self.checks if c.hard and not c.ok]
