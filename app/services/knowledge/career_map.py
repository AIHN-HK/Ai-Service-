"""
World-of-Work career map (ACT) from data/knowledge/act_map.json (built by scripts/build_act_map.py).

Data only; wording sent to the agent lives in app/prompts/companion/tools/career_map_*.md.
"""

from __future__ import annotations

import json
from functools import lru_cache

from app.core.config import settings
from app.utils.text import norm

# Sources for the student's own research (static for now; later from the knowledge CMS).
SOURCES = {
    "career": [
        ("O*NET OnLine (mô tả nghề, kỹ năng, triển vọng; tiếng Anh)", "https://www.onetonline.org/"),
        ("TopCV (tin tuyển dụng, mức lương thực tế)", "https://www.topcv.vn/"),
        ("VietnamWorks (tin tuyển dụng, yêu cầu công việc)", "https://www.vietnamworks.com/"),
        ("Hỏi trực tiếp người đang làm nghề (người thân, anh chị khóa trên)", ""),
    ],
    "school": [
        ("Tuyensinh247 (điểm chuẩn, tổ hợp, chỉ tiêu các trường)", "https://tuyensinh247.com/"),
        ("Cổng thông tin tuyển sinh của Bộ GD&ĐT", "https://thisinh.thitotnghiepthpt.edu.vn/"),
        ("Trang tuyển sinh chính thức của trường (tìm '<tên trường> tuyển sinh')", ""),
    ],
}
_SCHOOL_WORDS = ("trường", "truong", "điểm chuẩn", "diem chuan", "tuyển sinh", "tuyen sinh", "school")


@lru_cache(maxsize=1)
def load() -> dict:
    return json.loads((settings.KNOWLEDGE_DATA_DIR / "act_map.json").read_text(encoding="utf-8"))


def area(holland_group: str) -> dict | None:
    """Career area (khối) of a normalized Holland group: {id, ten, nhom: [{chu, ten, nghe: [{ten, ma}]}]}."""
    return next((k for k in load()["khoi"] if k["id"] == holland_group), None)


def cluster(letter: str) -> tuple[dict, dict] | None:
    """(area, cluster) by cluster letter (A-Z), or None."""
    c = letter.strip().upper()[:1]
    for k in load()["khoi"]:
        for n in k["nhom"]:
            if n["chu"] == c:
                return k, n
    return None


def missing_in_source(letter: str) -> bool:
    """Cluster letters the source PDF does not contain (e.g. K-N)."""
    return letter.strip().upper()[:1] in load().get("thieu_trong_nguon", [])


def search_careers(name: str, limit: int = 10) -> list[dict]:
    """Careers whose name contains / is contained in `name`: [{name, code, letter, cluster, area}]."""
    q = norm(name)
    hits = []
    for k in load()["khoi"]:
        for n in k["nhom"]:
            for x in n["nghe"]:
                if q and (q in norm(x["ten"]) or norm(x["ten"]) in q):
                    hits.append({"name": x["ten"], "code": x["ma"], "letter": n["chu"], "cluster": n["ten"],
                                 "area": k["ten"]})
    return hits[:limit]


# Vietnamese names the (translated ACT) map words differently.
_SYNONYMS = {"mầm non": "mẫu giáo", "mam non": "mau giao"}


def _pairs(text: str) -> set[str]:
    """Adjacent word pairs ("giáo viên", "mẫu giáo"): single Vietnamese syllables say too little on their own."""
    w = norm(text).replace(",", " ").replace("/", " ").replace("(", " ").replace(")", " ").split()
    return {f"{x} {y}" for x, y in zip(w, w[1:])} or set(w)


def similar_careers(name: str, limit: int = 5) -> list[dict]:
    """Closest careers by shared word pairs when search_careers finds nothing (same shape, best first)."""
    q = f" {norm(name)} "
    for a, b in _SYNONYMS.items():
        q = q.replace(f" {a} ", f" {b} ")
    want = _pairs(q)
    scored = []
    for k in load()["khoi"]:
        for n in k["nhom"]:
            for x in n["nghe"]:
                shared = len(want & _pairs(x["ten"]))
                if shared:
                    scored.append((-shared, x["ten"], {"name": x["ten"], "code": x["ma"], "letter": n["chu"],
                                                       "cluster": n["ten"], "area": k["ten"]}))
    return [d for _, _, d in sorted(scored, key=lambda t: t[:2])][:limit]


def sources(topic: str) -> list[dict]:
    """Self-research sources for a topic (school or career): [{name, url}]."""
    t = topic.casefold()
    key = "school" if any(w in t for w in _SCHOOL_WORDS) else "career"
    return [{"name": n, "url": u} for n, u in SOURCES[key]]


def all_career_names() -> list[str]:
    return [x["ten"] for k in load()["khoi"] for n in k["nhom"] for x in n["nghe"]]


def find_career(name: str) -> str | None:
    """Canonical map name on an exact match (case/space-insensitive), or a unique containment match."""
    q = norm(name)
    names = all_career_names()
    exact = [n for n in names if norm(n) == q]
    if exact:
        return exact[0]
    loose = [n for n in names if q and (q in norm(n) or norm(n) in q)]
    return loose[0] if len(loose) == 1 else None
