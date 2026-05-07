"""MongoDB connection and collection factory."""
from __future__ import annotations

from datetime import timedelta
from functools import lru_cache

from pymongo import ASCENDING, MongoClient
from pymongo.collection import Collection
from pymongo.database import Database

from kino_constructor.config import get_settings


@lru_cache(maxsize=1)
def get_client() -> MongoClient:
    settings = get_settings()
    return MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=5000)


def get_db() -> Database:
    return get_client()[get_settings().mongodb_db]


def episodes() -> Collection:
    return get_db()["episodes"]


def style_guide() -> Collection:
    return get_db()["style_guide"]


def character_vault() -> Collection:
    return get_db()["character_vault"]


def prompt_library() -> Collection:
    return get_db()["prompt_library"]


def ensure_indexes() -> None:
    """Idempotent; safe to call on every CLI invocation."""
    settings = get_settings()
    ttl_seconds = int(timedelta(days=settings.checkpoint_ttl_days).total_seconds())

    episodes().create_index([("episode_id", ASCENDING)], unique=True)
    episodes().create_index([("phase", ASCENDING)])
    # 180-day archive (overrides TZ's 30 days — see CLAUDE.md rationale)
    episodes().create_index(
        [("created_at", ASCENDING)],
        expireAfterSeconds=ttl_seconds,
        name="ttl_created_at",
    )
    prompt_library().create_index([("scene_visual_type", ASCENDING)])
    prompt_library().create_index([("used_as_is", ASCENDING)])
    character_vault().create_index([("name", ASCENDING)], unique=True)
