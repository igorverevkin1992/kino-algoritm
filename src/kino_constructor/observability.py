"""Logging + LangSmith bootstrap.

Called once from the CLI entrypoint so every command starts with consistent
log formatting and (optionally) LangSmith tracing wired up.
"""
from __future__ import annotations

import logging
import os

from kino_constructor.config import get_settings


def init_logging() -> None:
    """Configure root logger from KINO_LOG_LEVEL. Idempotent."""
    settings = get_settings()
    if logging.getLogger().handlers:
        # Already initialised — just adjust the level.
        logging.getLogger().setLevel(settings.log_level)
        return
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def init_langsmith() -> None:
    """Wire LangSmith tracing only if explicitly enabled and keyed."""
    settings = get_settings()
    if not (settings.langchain_tracing_v2 and settings.langsmith_api_key):
        return
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_API_KEY"] = settings.langsmith_api_key
    os.environ["LANGCHAIN_PROJECT"] = settings.langsmith_project


def init_observability() -> None:
    init_logging()
    init_langsmith()
