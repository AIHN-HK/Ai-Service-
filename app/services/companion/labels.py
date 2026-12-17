"""Labels shared by the briefing, the recorder and the journey page (text lives in prompts/companion/shared/labels.yaml)."""

from __future__ import annotations

from app.utils.prompt_loader import load_yaml, render_phrase

_PATH = "companion/shared/labels.yaml"


def labels() -> dict:
    return load_yaml(_PATH)


def status_label(status: str) -> str:
    return labels()["statuses"][status]


def web_form_label(form: str) -> str:
    return labels()["web_forms"][form]


def missing(key: str, **variables) -> str:
    return render_phrase(_PATH, f"thieu.{key}", **variables)
