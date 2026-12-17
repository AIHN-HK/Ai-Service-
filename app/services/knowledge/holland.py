"""
Holland RIASEC: group names, descriptions, special cases from the guidance process, result data for prompts.

Score scale: 0..N per group, N = questions per group (36 questions -> 6). Backend sends
test_json = {ranked: [{type, score}], scores: {R: n, ...}, top3: [..], top_code}.
Wording for the result lives in app/prompts/companion/shared/holland_result.md.
"""

from __future__ import annotations

import logging

from app.core.config import settings
from app.utils.text import plain

logger = logging.getLogger(__name__)

GROUPS = "RIASEC"
LEGACY_MAX_SCORE = 18  # old 54-question test (9 per group, 0-2 each)

GROUP_NAMES = {
    "R": "Kỹ thuật",
    "I": "Nghiên cứu",
    "A": "Nghệ thuật",
    "S": "Xã hội",
    "E": "Quản lý",
    "C": "Nghiệp vụ",
}
GROUP_DESCRIPTIONS = {
    "R": "Thích làm việc với vật cụ thể: máy móc, dụng cụ, cây cối, con vật, vận động ngoài trời; khéo tay, thẳng thắn.",
    "I": "Thích quan sát, tìm tòi, phân tích, giải quyết vấn đề bằng tư duy logic.",
    "A": "Có khả năng nghệ thuật, sáng tác, trực giác; thích làm việc tự do, không theo kế hoạch trước; giàu tưởng tượng.",
    "S": "Thích cung cấp, giảng giải thông tin; thích giúp đỡ, huấn luyện, chăm sóc người khác; có khả năng ngôn ngữ.",
    "E": "Thích làm việc với người khác, tác động, thuyết phục, lãnh đạo hoặc quản lý vì mục tiêu tổ chức, lợi ích kinh tế.",
    "C": "Thích làm việc với dữ liệu, con số; việc đòi hỏi chi tiết, tỉ mỉ, cẩn thận; làm theo quy trình, hướng dẫn.",
}
# Opposite corners of the hexagon: R-S, I-E, A-C
OPPOSITE = {"R": "S", "S": "R", "I": "E", "E": "I", "A": "C", "C": "A"}

_ALIASES = {
    "R": ("r", "ky thuat", "realistic"),
    "I": ("i", "nghien cuu", "investigative"),
    "A": ("a", "nghe thuat", "artistic"),
    "S": ("s", "xa hoi", "social"),
    "E": ("e", "quan ly", "enterprising"),
    "C": ("c", "nghiep vu", "conventional"),
}


def normalize_group(text: str | None) -> str | None:
    """'Nghiệp vụ' / 'C' / 'nhóm C' -> 'C'."""
    if not text:
        return None
    t = plain(text).replace("nhom", "").strip(" .:-()")
    for letter, names in _ALIASES.items():
        if t in names or t == letter.lower():
            return letter
    for letter, names in _ALIASES.items():
        if any(len(n) > 1 and n in t for n in names):
            return letter
    return None


def scores_of(test_json: dict) -> dict[str, float]:
    """Group scores from `scores` (dict) or `ranked` ([{type, score}])."""
    out: dict[str, float] = {}
    raw = test_json.get("scores")
    if isinstance(raw, dict):
        for g, v in raw.items():
            if g in GROUPS and isinstance(v, (int, float)):
                out[g] = v
    for item in test_json.get("ranked") or []:
        if isinstance(item, dict) and item.get("type") in GROUPS and isinstance(item.get("score"), (int, float)):
            out.setdefault(item["type"], item["score"])
    return out


def ranked(test_json: dict) -> list[str]:
    """Groups high to low. Backend's `ranked` order wins (it applies the tie-break priority)."""
    order: list[str] = []
    for item in test_json.get("ranked") or []:
        g = item.get("type") if isinstance(item, dict) else item
        if g in GROUPS and g not in order:
            order.append(g)
    if len(order) == len(GROUPS):
        return order
    scores = scores_of(test_json)
    rest = sorted((g for g in GROUPS if g not in order), key=lambda g: -scores.get(g, 0))
    return order + rest


def top3(test_json: dict) -> list[str]:
    given = [g for g in (test_json.get("top3") or []) if g in GROUPS]
    return given[:3] if len(given) >= 3 else ranked(test_json)[:3]


def max_score(test_json: dict) -> int:
    """Scale of the test: explicit `max_score`, else configured N, else the legacy 0-18 scale."""
    explicit = test_json.get("max_score")
    if isinstance(explicit, int) and explicit > 0:
        return explicit
    n = settings.HOLLAND_QUESTIONS_PER_GROUP
    scores = scores_of(test_json)
    if scores and max(scores.values()) > n:
        logger.info("Holland scores above %s: assuming legacy 0-%s scale", n, LEGACY_MAX_SCORE)
        return LEGACY_MAX_SCORE
    return n


def special_case(scores: dict[str, float], scale: int) -> str | None:
    """Three special cases from the guidance process, scaled to 0..scale.

    - all_high: every group >= 2/3 of the scale (12-18 on the 0-18 scale)
    - all_low:  every group <= 1/3 of the scale (0-6 on the 0-18 scale)
    - opposite: the top two groups are opposite corners AND about equal (diff <= scale/18, at least 1)
    """
    if not scores:
        return None
    vals = [scores.get(g, 0) for g in GROUPS]
    if all(v * 3 >= scale * 2 for v in vals):
        return "all_high"
    if all(v * 3 <= scale for v in vals):
        return "all_low"
    order = sorted(GROUPS, key=lambda g: -scores.get(g, 0))
    a, b = order[0], order[1]
    if OPPOSITE[a] == b and abs(scores.get(a, 0) - scores.get(b, 0)) <= max(1, scale / 18):
        return "opposite"
    return None


def result_data(test_json: dict) -> dict:
    """Variables for shared/holland_result.md."""
    scores = scores_of(test_json)
    scale = max_score(test_json)
    return {
        "scores": [{"group": g, "name": GROUP_NAMES[g], "score": _fmt(scores.get(g))} for g in ranked(test_json)],
        "max_score": scale,
        "top3": [{"group": g, "name": GROUP_NAMES[g], "description": GROUP_DESCRIPTIONS[g]} for g in top3(test_json)],
        "special": special_case(scores, scale),
    }


def has_result(test_json: dict | None) -> bool:
    return bool(test_json) and bool(scores_of(test_json) or test_json.get("top3"))


def _fmt(v: float | None) -> str:
    if v is None:
        return "?"
    return str(int(v)) if float(v).is_integer() else f"{v:.1f}"
