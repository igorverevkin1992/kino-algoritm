"""Centralised settings loaded from environment / .env."""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    # API keys
    gemini_api_key: str
    anthropic_api_key: str

    # Model routing (TZ names mapped to current concrete IDs via .env)
    screenwriter_model: str
    screenwriter_fallback_model: str
    prompter_model: str
    organizer_model: str
    assembler_model: str
    seo_model: str

    # Persistence
    mongodb_uri: str
    mongodb_db: str
    checkpoint_ttl_days: int

    # Paths
    projects_root: Path
    # None means: use the package-bundled style_guide.yaml.
    style_guide_path: Path | None

    # Monitoring
    langsmith_api_key: str | None
    langsmith_project: str
    langchain_tracing_v2: bool

    # Logging
    log_level: str


def _env(key: str, default: str | None = None, *, required: bool = False) -> str:
    val = os.getenv(key, default)
    if required and not val:
        raise RuntimeError(f"Missing required environment variable: {key}")
    return val or ""


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings(
        # GEMINI is optional — `invoke_screenwriter_with_fallback` falls back
        # to Claude when the key is missing. ANTHROPIC powers prompter,
        # organizer, seo (and screenwriter fallback) so it's mandatory.
        gemini_api_key=_env("GEMINI_API_KEY"),
        anthropic_api_key=_env("ANTHROPIC_API_KEY", required=True),
        screenwriter_model=_env("SCREENWRITER_MODEL", "gemini-2.5-pro"),
        screenwriter_fallback_model=_env("SCREENWRITER_FALLBACK_MODEL", "claude-opus-4-7"),
        prompter_model=_env("PROMPTER_MODEL", "claude-sonnet-4-6"),
        organizer_model=_env("ORGANIZER_MODEL", "claude-sonnet-4-6"),
        assembler_model=_env("ASSEMBLER_MODEL", "claude-opus-4-7"),
        seo_model=_env("SEO_MODEL", "claude-sonnet-4-6"),
        mongodb_uri=_env("MONGODB_URI", "mongodb://localhost:27017"),
        mongodb_db=_env("MONGODB_DB", "kino_constructor"),
        checkpoint_ttl_days=int(_env("KINO_CHECKPOINT_TTL_DAYS", "180")),
        projects_root=Path(_env("KINO_PROJECTS_ROOT", "./projects")).resolve(),
        style_guide_path=(Path(p).resolve() if (p := os.getenv("KINO_STYLE_GUIDE")) else None),
        langsmith_api_key=os.getenv("LANGSMITH_API_KEY") or None,
        langsmith_project=_env("LANGSMITH_PROJECT", "kino-constructor"),
        langchain_tracing_v2=_env("LANGCHAIN_TRACING_V2", "false").lower() == "true",
        log_level=_env("KINO_LOG_LEVEL", "INFO").upper(),
    )
