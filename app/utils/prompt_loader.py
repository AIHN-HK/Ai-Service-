"""
Prompt loader: every piece of text sent to an LLM lives under `app/prompts/`; code only prepares data.

- `.md` files are Jinja templates (a static prompt is a template without variables): `render(path, **vars)`.
- `.yaml` files hold short phrases by key, each value a Jinja template: `render_phrase(path, "a.b", **vars)`.
  Raw access (e.g. tool descriptions): `load_yaml(path)`.

Missing variables raise immediately (StrictUndefined) instead of silently sending empty text to the LLM.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined, Template

from app.core.config import settings

_env = Environment(
    loader=FileSystemLoader(settings.PROMPTS_DIR),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
    autoescape=False,
)


def render(path: str, **variables: Any) -> str:
    """Render a template file under `app/prompts/` (e.g. "companion/agent/briefing.md")."""
    return _env.get_template(path).render(**variables).strip()


@lru_cache(maxsize=None)
def load_yaml(path: str) -> dict:
    return yaml.safe_load((settings.PROMPTS_DIR / path).read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def _phrase_template(path: str, key: str) -> Template:
    node: Any = load_yaml(path)
    for part in key.split("."):
        node = node[part]
    if not isinstance(node, str):
        raise KeyError(f"{path}: '{key}' is not a phrase")
    return _env.from_string(node)


def render_phrase(path: str, key: str, **variables: Any) -> str:
    """Render one phrase from a YAML file; nested keys use dots (e.g. "refuse.basket_before_map")."""
    return _phrase_template(path, key).render(**variables).strip()


def template_names(prefix: str = "") -> list[str]:
    """All template files under `app/prompts/` (optionally under `prefix`)."""
    return sorted(n for n in _env.list_templates() if n.startswith(prefix))


def environment() -> Environment:
    return _env
