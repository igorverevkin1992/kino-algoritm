"""Helpers to load the Global Style Guide YAML once per process."""
from __future__ import annotations

from functools import lru_cache
from typing import Any

import yaml

from kino_constructor.config import get_settings


@lru_cache(maxsize=1)
def load_style_guide() -> dict[str, Any]:
    path = get_settings().style_guide_path
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def style_guide_summary() -> str:
    """Compact text representation suitable for system prompts."""
    sg = load_style_guide()
    pos = ", ".join(sg["vocabulary"]["positive"])
    neg = ", ".join(sg["vocabulary"]["negative"])
    palette = ", ".join(sg["palette"]["base"] + sg["palette"]["accent"])
    return (
        f"STYLE: {sg['name']} (constructivist).\n"
        f"PALETTE: {palette}.\n"
        f"LIGHTING: {sg['lighting']['key']}; fill={sg['lighting']['fill']}.\n"
        f"EDITING: {sg['cinematography']['editing']}.\n"
        f"POSITIVE VOCAB: {pos}.\n"
        f"NEGATIVE VOCAB: {neg}.\n"
        f"STRUCTURE: {sg['structure']['hook_pct']}% hook + "
        f"{sg['structure']['proof_of_work_pct']}% proof-of-work; "
        f"target {sg['structure']['target_word_count'][0]}-"
        f"{sg['structure']['target_word_count'][1]} words."
    )
