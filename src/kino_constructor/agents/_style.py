"""Helpers to load the Global Style Guide YAML once per process.

The YAML is validated against a Pydantic schema so a malformed or partial
override file fails fast with a clear message at boot rather than crashing
mid-prompt with a `KeyError`.
"""
from __future__ import annotations

from functools import lru_cache
from importlib.resources import files
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, ValidationError

from kino_constructor.config import get_settings


class _Vocabulary(BaseModel):
    positive: list[str] = Field(min_length=1)
    negative: list[str] = Field(min_length=1)


class _Palette(BaseModel):
    base: list[str] = Field(default_factory=list)
    accent: list[str] = Field(default_factory=list)


class _Lighting(BaseModel):
    key: str = ""
    fill: str = ""


class _Cinematography(BaseModel):
    editing: str = ""


class _Structure(BaseModel):
    hook_pct: int = 10
    proof_of_work_pct: int = 90
    target_word_count: tuple[int, int] = (1300, 1500)


class StyleGuide(BaseModel):
    name: str = "constructivist"
    palette: _Palette = Field(default_factory=_Palette)
    lighting: _Lighting = Field(default_factory=_Lighting)
    cinematography: _Cinematography = Field(default_factory=_Cinematography)
    vocabulary: _Vocabulary
    structure: _Structure = Field(default_factory=_Structure)

    model_config = {"extra": "allow"}  # tolerate extra keys (typography/audio/openart)


def _validate(raw: dict[str, Any], source: str) -> StyleGuide:
    try:
        return StyleGuide.model_validate(raw)
    except ValidationError as exc:
        raise RuntimeError(
            f"style_guide.yaml at {source} is missing required fields:\n{exc}"
        ) from exc


@lru_cache(maxsize=1)
def load_style_guide() -> dict[str, Any]:
    """Load + validate style_guide.yaml. Returns the raw dict (for backward
    compatibility) but only after schema validation succeeds."""
    override = get_settings().style_guide_path
    if override and Path(override).exists():
        text = Path(override).read_text(encoding="utf-8")
        source = str(override)
    else:
        text = files("kino_constructor.templates").joinpath(
            "style_guide.yaml"
        ).read_text(encoding="utf-8")
        source = "<bundled>"
    raw = yaml.safe_load(text) or {}
    if not isinstance(raw, dict):
        raise RuntimeError(f"style_guide.yaml at {source} is not a YAML mapping")
    _validate(raw, source)
    return raw


def style_guide_summary() -> str:
    """Compact text representation suitable for system prompts."""
    sg = load_style_guide()
    voc = sg["vocabulary"]
    pos = ", ".join(voc["positive"])
    neg = ", ".join(voc["negative"])
    palette_parts = sg.get("palette", {}).get("base", []) + sg.get("palette", {}).get("accent", [])
    palette = ", ".join(palette_parts) or "—"
    lighting = sg.get("lighting", {})
    cinema = sg.get("cinematography", {})
    structure = sg.get("structure", {})
    target = structure.get("target_word_count", [1300, 1500])
    return (
        f"STYLE: {sg.get('name', 'constructivist')}.\n"
        f"PALETTE: {palette}.\n"
        f"LIGHTING: {lighting.get('key', '—')}; fill={lighting.get('fill', '—')}.\n"
        f"EDITING: {cinema.get('editing', '—')}.\n"
        f"POSITIVE VOCAB: {pos}.\n"
        f"NEGATIVE VOCAB: {neg}.\n"
        f"STRUCTURE: {structure.get('hook_pct', 10)}% hook + "
        f"{structure.get('proof_of_work_pct', 90)}% proof-of-work; "
        f"target {target[0]}-{target[1]} words."
    )
