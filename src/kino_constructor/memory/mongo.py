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
    """Idempotent; safe to call on every CLI invocation.

    TTL is keyed on `updated_at` so that active episodes never expire while
    being worked on. The index name embeds the TTL in seconds, so changing
    `KINO_CHECKPOINT_TTL_DAYS` produces a new index name and the old one is
    dropped explicitly — avoiding `IndexOptionsConflict`.
    """
    settings = get_settings()
    ttl_seconds = int(timedelta(days=settings.checkpoint_ttl_days).total_seconds())

    coll = episodes()
    coll.create_index([("episode_id", ASCENDING)], unique=True)
    coll.create_index([("phase", ASCENDING)])

    desired = f"ttl_updated_at_{ttl_seconds}"
    existing = {idx["name"] for idx in coll.list_indexes()}
    for name in existing:
        if name != desired and (name.startswith("ttl_") or name == "ttl_created_at"):
            try:
                coll.drop_index(name)
            except Exception:  # noqa: BLE001 — caller may lack dropIndex priv
                pass
    if desired not in existing:
        coll.create_index(
            [("updated_at", ASCENDING)],
            expireAfterSeconds=ttl_seconds,
            name=desired,
        )

    prompt_library().create_index([("scene_visual_type", ASCENDING)])
    prompt_library().create_index([("used_as_is", ASCENDING)])
    character_vault().create_index([("name", ASCENDING)], unique=True)
