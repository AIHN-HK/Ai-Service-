"""Text helpers: normalization, tokenization, quote verification, keyword overlap."""

from __future__ import annotations

import re
import unicodedata

_PUNCT = re.compile(r"[^\w\s%]", re.UNICODE)


def norm(text: str) -> str:
    """Case-folded, NFC, whitespace-collapsed text (for equality checks)."""
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def plain(text: str) -> str:
    """Lowercase without Vietnamese diacritics ("Nghiệp vụ" -> "nghiep vu")."""
    text = unicodedata.normalize("NFD", text.lower()).replace("đ", "d")
    return "".join(ch for ch in text if not unicodedata.combining(ch)).strip()


def tokens(text: str) -> list[str]:
    text = unicodedata.normalize("NFC", text).casefold()
    return _PUNCT.sub(" ", text).split()


def quote_ok(quote: str, sources: list[str], min_overlap: float = 0.8) -> bool:
    """A quote must come from a source: a substring (after normalization), or >= 80% of its words in one source."""
    q = tokens(quote)
    if not q:
        return False
    q_join = " ".join(q)
    for text in sources:
        t = tokens(text)
        if q_join in " ".join(t):
            return True
        bag = set(t)
        if sum(1 for w in q if w in bag) / len(q) >= min_overlap:
            return True
    return False


def overlap_score(query: str, text: str) -> float:
    """Share of the query's words (length > 1) found in the text."""
    q = {w for w in tokens(query) if len(w) > 1}
    if not q:
        return 0.0
    t = set(tokens(text))
    return sum(1 for w in q if w in t) / len(q)
