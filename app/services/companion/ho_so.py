"""
Profile form definition (prompts/companion/ho_so.yaml): the slots of step 1, per-career slots, the 11-item
career form, the SMART plan columns and the "solid" thresholds. Code reads structure from here; nothing
about the slots is hard-coded elsewhere.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from app.utils.prompt_loader import load_yaml

_PATH = "companion/ho_so.yaml"


@dataclass(frozen=True)
class SlotDef:
    key: str
    label: str
    mo_ta: str
    kieu: str  # "list" | "text"
    toi_thieu: int
    bat_buoc: bool
    ai_dien: bool


def raw() -> dict:
    return load_yaml(_PATH)


@lru_cache(maxsize=None)
def slots() -> dict[str, SlotDef]:
    """Step-1 slots, in display order."""
    return {k: SlotDef(key=k, label=v["label"], mo_ta=v["mo_ta"], kieu=v["kieu"], toi_thieu=int(v["toi_thieu"]),
                       bat_buoc=bool(v["bat_buoc"]), ai_dien=bool(v["ai_dien"]))
            for k, v in raw()["o"].items()}


def career_slots() -> dict[str, dict]:
    """Per-career slots the recorder may fill from chat: {key: {label, mo_ta}}."""
    return raw()["o_nghe"]


def career_form() -> dict[str, str]:
    """The 11 career-form items: {key: label}."""
    return raw()["bieu_mau_nghe"]


def step_name(n: int) -> str:
    return raw()["buoc"][n]


def smart() -> dict:
    return raw()["smart"]


def criteria() -> dict:
    return raw()["tieu_chi"]


def labels() -> dict:
    """Everything the journey page needs to label slots and forms (GET /journey -> ho_so_labels)."""
    r = raw()
    return {
        "buoc": r["buoc"],
        "o": {k: {"label": s.label, "kieu": s.kieu, "toi_thieu": s.toi_thieu, "bat_buoc": s.bat_buoc}
              for k, s in slots().items()},
        "o_nghe": {k: v["label"] for k, v in r["o_nghe"].items()},
        "bieu_mau_nghe": r["bieu_mau_nghe"],
        "quyet_dinh": r["quyet_dinh"],
        "smart": r["smart"],
    }
