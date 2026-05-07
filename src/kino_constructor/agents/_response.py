"""Response normalisation helpers shared by non-structured-output agents.

`AIMessage.content` from langchain providers can be:
  - a plain `str` (Gemini, OpenAI),
  - a `list[dict]` with `{"type": "text", "text": "..."}` blocks (raw API form),
  - a `list[TextBlock]` with typed objects exposing a `.text` attribute (Anthropic).

Claude also wraps JSON in ```json fences when asked to "return JSON ONLY".
This module provides one entry point per concern so each agent stays terse.
"""
from __future__ import annotations

import json
import re
from typing import Any

_FENCE_RE = re.compile(r"^\s*```(?:json|JSON)?\s*\n?(.*?)\n?```\s*$", re.DOTALL)


def extract_text(content: Any) -> str:
    if isinstance(content, str):
        text = content
    elif isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict):
                parts.append(block.get("text", "") or "")
            else:
                parts.append(getattr(block, "text", "") or "")
        text = "".join(parts)
    else:
        text = str(content)
    match = _FENCE_RE.match(text)
    return (match.group(1) if match else text).strip()


def parse_json_or_raise(content: Any, agent_name: str) -> Any:
    text = extract_text(content)
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        snippet = text[:200].replace("\n", " ")
        raise RuntimeError(
            f"{agent_name} returned non-JSON (first 200 chars): {snippet!r}"
        ) from exc
