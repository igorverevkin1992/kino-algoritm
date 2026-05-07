"""LLM client factories. Centralised so model swaps happen in one place."""
from __future__ import annotations

import logging
from typing import Any

from kino_constructor.config import get_settings

logger = logging.getLogger(__name__)


def gemini_client(model: str | None = None, **kwargs: Any):
    from langchain_google_genai import ChatGoogleGenerativeAI

    s = get_settings()
    return ChatGoogleGenerativeAI(
        model=model or s.screenwriter_model,
        google_api_key=s.gemini_api_key,
        temperature=kwargs.pop("temperature", 0.7),
        **kwargs,
    )


def anthropic_client(model: str, **kwargs: Any):
    from langchain_anthropic import ChatAnthropic

    s = get_settings()
    return ChatAnthropic(
        model=model,
        anthropic_api_key=s.anthropic_api_key,
        temperature=kwargs.pop("temperature", 0.6),
        max_tokens=kwargs.pop("max_tokens", 8000),
        **kwargs,
    )


def screenwriter_llm():
    """Preferred-first selection (no runtime fallback): Gemini if key is set,
    otherwise Claude. For real fallback on transient Gemini failures use
    `invoke_screenwriter_with_fallback()`."""
    s = get_settings()
    if s.gemini_api_key:
        return gemini_client(s.screenwriter_model)
    return anthropic_client(s.screenwriter_fallback_model)


def invoke_screenwriter_with_fallback(messages, schema):
    """Try Gemini first; on any provider error fall back to Claude.

    Both langchain-anthropic and langchain-google-genai support
    `with_structured_output(BaseModel)`; we wrap the call so a transient
    Gemini failure doesn't kill the whole episode.
    """
    s = get_settings()
    if s.gemini_api_key:
        try:
            return (
                gemini_client(s.screenwriter_model)
                .with_structured_output(schema)
                .invoke(messages)
            )
        except Exception as exc:  # noqa: BLE001 — provider-specific exc types vary
            logger.warning(
                "Gemini screenwriter call failed (%s); falling back to Claude.",
                exc.__class__.__name__,
            )
    return (
        anthropic_client(s.screenwriter_fallback_model)
        .with_structured_output(schema)
        .invoke(messages)
    )


def prompter_llm():
    return anthropic_client(get_settings().prompter_model)


def organizer_llm():
    return anthropic_client(get_settings().organizer_model)


# Note: Assembler is fully deterministic (FCPXML + script template) — no LLM
# call. The `ASSEMBLER_MODEL` env var is reserved for a future variant that
# generates an editorial-notes block.


def seo_llm():
    return anthropic_client(get_settings().seo_model)
