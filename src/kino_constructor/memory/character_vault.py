"""Character Vault — repository of recurring characters with reference images."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from kino_constructor.memory.mongo import character_vault


def upsert_character(
    name: str,
    description: str,
    reference_paths: list[str],
    tags: list[str] | None = None,
) -> None:
    now = datetime.now(timezone.utc)
    character_vault().update_one(
        {"name": name},
        {
            "$set": {
                "description": description,
                "reference_paths": reference_paths,
                "tags": tags or [],
                "updated_at": now,
            },
            "$setOnInsert": {"created_at": now},
        },
        upsert=True,
    )


def find_character(name: str) -> dict[str, Any] | None:
    return character_vault().find_one({"name": name})


def search_by_tag(tag: str) -> list[dict[str, Any]]:
    return list(character_vault().find({"tags": tag}))


def list_all() -> list[dict[str, Any]]:
    return list(character_vault().find({}, {"_id": 0}))
