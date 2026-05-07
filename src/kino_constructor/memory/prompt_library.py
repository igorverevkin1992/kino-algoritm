"""Prompt Library — successful prompts retained for few-shot learning."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from kino_constructor.graph.state import PromptBlock
from kino_constructor.memory.mongo import prompt_library


def save_prompt_outcome(
    *,
    episode_id: str,
    block: PromptBlock,
    used_as_is: bool,
    edited_version: str | None = None,
) -> None:
    """Persist author's verdict for a prompt. Used for few-shot training."""
    prompt_library().update_one(
        {"prompt_id": block.prompt_id},
        {
            "$set": {
                "episode_id": episode_id,
                "scene_id": block.scene_id,
                "scene_visual_type": block.visual_type,
                "positive": block.positive,
                "negative": block.negative,
                "aspect_ratio": block.aspect_ratio,
                "suggested_model": block.suggested_model,
                "used_as_is": used_as_is,
                "edited_version": edited_version,
                "scored_at": datetime.now(timezone.utc),
            }
        },
        upsert=True,
    )


def load_few_shot_examples(
    *, visual_type: str, limit: int = 4
) -> list[dict[str, Any]]:
    """Best successful examples for a given visual type, newest first."""
    cursor = (
        prompt_library()
        .find(
            {"used_as_is": True, "scene_visual_type": visual_type},
            {"_id": 0, "positive": 1, "negative": 1, "scene_id": 1},
        )
        .sort("scored_at", -1)
        .limit(limit)
    )
    return list(cursor)
