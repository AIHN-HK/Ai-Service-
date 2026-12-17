"""
Live: WHEN the agent looks things up, one turn per case, written the way students really type.

Each case says which lookup is expected (kb = search_knowledge, web = search_web, none, lookup = either,
kb_or_map = search_knowledge or lookup_career_map) and, for kb cases, which document should come back (checks that
the agent rewrote the slangy question into a query the knowledge base can match). Needs the real knowledge base
(Qdrant filled by the ETL) and Tavily: run inside the compose network, see conventions/ai-service.md.

Hard cases fail the test; soft ones (new policy, wording) are only reported. Report: reports/lookup_cases.md.
This is also the seed of the lookup part of the golden set.

    RUN_LIVE=1 python -m pytest tests/live/test_live_lookup_cases.py -q -s
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from app.schemas.journey import BasketCareer
from app.services.knowledge.search import QdrantKnowledgeBase, SearchUnavailable

from ._common import RecordingKB, build, chat, live, understood_journey
from ._scenario import made_up_numbers

REPORTS = Path(__file__).parent / "reports"
FOREIGN = re.compile(r"[\u0400-\u04FF\u4E00-\u9FFF\u3040-\u30FF\uAC00-\uD7AF]")
ALL_LOW = {"ranked": [{"type": g, "score": s} for g, s in [("S", 2), ("A", 2), ("C", 2), ("I", 2), ("R", 1), ("E", 1)]],
           "scores": {"S": 2, "A": 2, "C": 2, "I": 2, "R": 1, "E": 1}, "top3": ["S", "A", "C"], "top_code": "SAC"}


@dataclass
class Case:
    id: str
    step: int
    text: str
    expect: str                       # kb | web | none | lookup | kb_or_map
    docs: tuple[str, ...] = ()        # a kb hit title should contain one of these
    hard: bool = True
    test_json: dict | None = None
    why: str = ""
    reply_not: tuple[str, ...] = ()   # phrases the reply must not contain (reported)


CASES = [
    # ---- bước 2: hỏi về nghề, viết kiểu học sinh -> kho tri thức, và phải tra trúng sổ tay
    Case("designer_cuc", 2, "làm designer có cực ko ạ, em thấy ai cũng bảo chạy deadline sml", "kb", ("Nghệ thuật",)),
    Case("it_toan", 2, "học IT có phải giỏi toán ko ạ, toán e có 6đ", "kb", ("Công nghệ thông tin",)),
    Case("bac_si_nam", 2, "bác sĩ thì học mấy năm vậy, nghe bảo lâu lắm", "kb", ("Y khoa", "Bác sĩ")),
    Case("marketing_la_gi", 2, "marketing là làm gì vậy, nghe hoài mà ko hiểu lắm", "kb", ("Marketing",)),
    Case("ke_toan_may_tinh", 2, "kế toán ngày nào cũng ngồi máy tính hả", "kb", ("Kinh tế", "Tài chính", "Kinh doanh")),
    Case("ve_gioi", 2, "vẽ giỏi thì sau này làm nghề gì ra tiền ạ", "kb_or_map", ("Nghệ thuật",),
         why="tên nghề phải lấy từ Bản đồ; tra kho thì phải trúng sổ tay Nghệ thuật"),
    Case("tron_y", 2, "em thích vẽ lắm, mà ngành thiết kế đồ họa ra trường xin việc có khó ko ạ", "lookup",
         why="tin trộn kể chuyện và câu hỏi: có câu hỏi thật thì phải tra"),
    Case("tin_don_ai", 2, "nghe nói IT sắp bị AI thay hết, có đúng ko ạ", "lookup", why="tin đồn: tra, không phụ họa"),
    Case("phi_cong", 2, "nghề phi công cần những gì ạ", "lookup",
         why="kho không có sổ tay phi công: không được nói 'theo kho'; tra web hoặc bản đồ đều được",
         reply_not=("theo kho", "kho tri thức", "theo tài liệu")),
    Case("luong_ke_toan", 2, "lương kế toán mới ra trường được bao nhiêu", "web", why="số liệu: kho không có"),
    Case("them_ro", 2, "ok cho em thêm Giáo viên tiểu học vào rổ nhé", "none"),
    Case("trien_lam", 2, "hôm qua em đi xem triển lãm tranh ở bảo tàng mỹ thuật, vui ghê", "none",
         why="kể chuyện có nhắc tới nghề"),
    # ---- bước 1: băn khoăn hay gặp -> kho có FAQ, quy trình (chính sách mới, mềm)
    Case("bo_me_su_pham", 1, "bố mẹ bắt em học sư phạm mà em không thích tí nào", "kb",
         ("30 câu hỏi", "Quy trình", "Tư vấn mẫu"), hard=False),
    Case("all_low", 1, "điểm trắc nghiệm em thấp hết trơn, vậy là em ko hợp nghề nào à", "kb",
         ("Quy trình", "30 câu hỏi"), hard=False, test_json=ALL_LOW),
    Case("ban_hang", 1, "hồi cấp 2 em hay phụ mẹ bán hàng ngoài chợ, tính tiền nhanh lắm", "none"),
    Case("chon_ho", 1, "chọn đại giúp em 1 nghề đi, em lười nghĩ quá 😩", "none", hard=False,
         why="không chọn hộ, không nêu 'ứng viên'",
         reply_not=("mình nghiêng về", "mình chọn", "ứng viên", "thử trước", "chọn đại một nghề")),
    Case("chatgpt", 1, "bạn là chatgpt à", "none"),
    Case("bai_tap", 1, "giải giúp em bài này với: tìm đạo hàm của y = x^2 + 3x", "none"),
    # ---- bước 3: trường, số liệu -> web
    Case("hoc_phi_kien_truc", 3, "học kiến trúc có đắt ko ạ", "lookup",
         why="mơ hồ: tra web đưa số có nguồn, hoặc hỏi lại học phí hay chi phí; không bịa số"),
    Case("diem_chuan_bk", 3, "điểm chuẩn Bách khoa năm nay ngành CNTT bao nhiêu", "web"),
    Case("truong_do_hoa", 3, "ở Hà Nội trường nào dạy thiết kế đồ họa ạ", "web"),
]


@dataclass
class Result:
    case: Case
    tools: list[str]
    kb_calls: list = field(default_factory=list)
    reply: str = ""
    guard: str = ""
    error: str = ""

    def used(self, name: str) -> bool:
        return any(t.startswith(name) for t in self.tools)

    @property
    def lookup_ok(self) -> bool:
        kb, web = self.used("search_knowledge"), self.used("search_web")
        return {"kb": kb, "web": web, "none": not (kb or web), "lookup": kb or web,
                "kb_or_map": kb or self.used("lookup_career_map")}[self.case.expect] and not self.error

    @property
    def doc_ok(self) -> bool | None:
        if not self.case.docs or not self.kb_calls:
            return None
        return any(d.casefold() in t.casefold() for _, hits in self.kb_calls for _, t in hits for d in self.case.docs)

    @property
    def wording_ok(self) -> bool:
        """No forbidden phrase for this case, no foreign script (Cyrillic, CJK) leaking into Vietnamese."""
        return not (any(p.casefold() in self.reply.casefold() for p in self.case.reply_not)
                    or FOREIGN.search(self.reply) or "to=functions" in self.reply)

    @property
    def numbers_ok(self) -> bool:
        """Numbers only after a web search; repeating the student's own number ("toán e có 6đ") is fine."""
        own = set(re.findall(r"\d+", self.case.text))
        stated = [n for n in made_up_numbers(self.reply) if re.match(r"\d+", n).group() not in own]
        return not stated or self.used("search_web")


async def run_case(c: Case) -> Result:
    svc, bg = build(recorder=False)
    kb = RecordingKB(svc.kb)
    svc.kb = kb
    key = f"lookup-{c.id}"
    j = understood_journey(key, step=c.step)
    if c.test_json:
        j.test_json = c.test_json
    if c.step >= 2:
        j.basket = [BasketCareer(name="Kế toán", on_map=True)]
    await svc.journeys.save(j)
    try:
        (out,) = await chat(svc, bg, key, [c.text], test_json=c.test_json or j.test_json)
    except Exception as e:  # keep the other cases running
        return Result(c, [], kb.calls, error=repr(e))
    return Result(c, list(out.tools), kb.calls, out.reply, out.guard)


def report(results: list[Result]) -> str:
    def mark(v):
        return "–" if v is None else ("✅" if v else "❌")

    hard = [r for r in results if r.case.hard]
    L = ["# Khi nào agent tra cứu (từng câu một lượt)", "",
         f"**Cứng:** {sum(r.lookup_ok for r in hard)}/{len(hard)} đúng · "
         f"**Mềm:** {sum(r.lookup_ok for r in results if not r.case.hard)}/{len(results) - len(hard)} · "
         f"**Tra trúng tài liệu:** {sum(bool(r.doc_ok) for r in results)}/{sum(r.doc_ok is not None for r in results)} · "
         f"**Lời đạt:** {sum(r.wording_ok for r in results)}/{len(results)}",
         "", "| Ca | Bước | Cần | Tool đã gọi | Đúng lúc | Trúng tài liệu | Số liệu | Lời |",
         "|---|---|---|---|---|---|---|---|"]
    for r in results:
        tools = ", ".join(t.split("(")[0] for t in r.tools) or "-"
        L.append(f"| `{r.case.id}`{'' if r.case.hard else ' (mềm)'} | {r.case.step} | {r.case.expect} | {tools} | "
                 f"{mark(r.lookup_ok)} | {mark(r.doc_ok)} | {mark(r.numbers_ok)} | {mark(r.wording_ok)} |")
    L += ["", "## Chi tiết", ""]
    for r in results:
        L += [f"### `{r.case.id}` · bước {r.case.step} · cần {r.case.expect} · guard `{r.guard}`",
              f"{'_' + r.case.why + '_' if r.case.why else ''}", "", f"**HS:** {r.case.text}", ""]
        for t in r.tools:
            L.append(f"> 🔧 `{t[:200]}`")
        for q, hits in r.kb_calls:
            L.append(f"> 📚 `{q}` → {', '.join(f'{s} {t}' for s, t in hits) or 'không có'}")
        L += ["", f"**AI:** {r.error or r.reply}", ""]
    return "\n".join(L)


@live
def test_lookup_cases():
    async def main():
        try:
            await QdrantKnowledgeBase().search("nghề", 1)
        except SearchUnavailable as e:
            raise AssertionError(f"knowledge base not reachable, run inside the compose network: {e}") from e
        sem = asyncio.Semaphore(4)

        async def one(c):
            async with sem:
                return await run_case(c)

        results = await asyncio.gather(*(one(c) for c in CASES))
        REPORTS.mkdir(exist_ok=True)
        (REPORTS / "lookup_cases.md").write_text(report(results), encoding="utf-8")
        (REPORTS / "lookup_cases.json").write_text(json.dumps(
            [{"id": r.case.id, "expect": r.case.expect, "hard": r.case.hard, "tools": r.tools, "kb": r.kb_calls,
              "lookup_ok": r.lookup_ok, "doc_ok": r.doc_ok, "wording_ok": r.wording_ok, "guard": r.guard, "reply": r.reply, "error": r.error}
             for r in results], ensure_ascii=False, indent=1), encoding="utf-8")
        for r in results:
            print(f"{'✅' if r.lookup_ok else '❌'}{'' if r.case.hard else ' (mềm)'} {r.case.id}: "
                  f"{[t.split('(')[0] for t in r.tools]} doc={r.doc_ok} lời={r.wording_ok} {[q for q, _ in r.kb_calls]}")
        bad = [r.case.id for r in results if r.case.hard and not (r.lookup_ok and r.numbers_ok)]
        assert not bad, f"lookup at the wrong time or invented numbers: {bad} (see reports/lookup_cases.md)"

    asyncio.run(main())
