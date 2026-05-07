"""Pydantic schemas — single source of truth for inter-agent contracts."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field


class Phase(str, Enum):
    INIT = "init"
    SCRIPT = "script"
    PROMPTS = "prompts"
    MANUAL_WORK = "manual_work"
    ORGANIZING = "organizing"
    ASSEMBLY = "assembly"
    SEO = "seo"
    DONE = "done"


# ----------------------------------------------------------------------------
# Screenwriter output: AV-script (StudioBinder two-column format)
# ----------------------------------------------------------------------------

class Scene(BaseModel):
    """One scene of the AV script. Two-column StudioBinder structure."""
    scene_id: str = Field(description="Stable identifier, e.g. sc01")
    scene_number: int
    duration_seconds: float = Field(ge=0.5, le=120)
    section: Literal["hook", "proof_of_work", "outro"]
    audio: str = Field(description="Voiceover text for column A")
    visual_intent: str = Field(
        description="What MUST appear on screen (column B). NOT a prompt — "
                    "this is intent that Prompter will translate."
    )
    visual_type: Literal["still", "clip", "aroll", "cutaway", "title_card"]
    notes: str | None = None


class ScriptSchema(BaseModel):
    title: str
    logline: str = Field(max_length=300)
    target_word_count: int = Field(ge=1000, le=2000)
    actual_word_count: int
    scenes: list[Scene] = Field(min_length=4)
    approved_at: datetime | None = None
    revision: int = 0


# ----------------------------------------------------------------------------
# Prompter output: ready-to-paste OpenArt prompts
# ----------------------------------------------------------------------------

class PromptBlock(BaseModel):
    prompt_id: str = Field(default_factory=lambda: str(uuid4()))
    scene_id: str
    visual_type: Literal["still", "clip", "cutaway", "title_card"]
    positive: str = Field(min_length=20)
    negative: str
    aspect_ratio: str = "16:9"
    suggested_model: str = "FLUX.1 [pro]"
    iterations_recommended: int = Field(default=4, ge=1, le=16)
    feedback_used_as_is: bool | None = None  # set later by `kino feedback`


# ----------------------------------------------------------------------------
# Organizer output: asset manifest
# ----------------------------------------------------------------------------

class AssetEntry(BaseModel):
    original_path: str
    renamed_path: str
    scene_id: str
    asset_type: Literal["still", "clip", "aroll", "audio"]
    sequence: int
    duration_seconds: float | None = None  # None for stills
    width: int | None = None
    height: int | None = None
    codec: str | None = None
    container: str | None = None


class AssetManifest(BaseModel):
    media_folder: str
    assets: list[AssetEntry]
    coverage_report: dict[str, bool]  # scene_id -> covered?
    missing_scenes: list[str]
    confirmed_at: datetime | None = None


# ----------------------------------------------------------------------------
# Assembler output: timeline package
# ----------------------------------------------------------------------------

class TimelineOutput(BaseModel):
    fcpxml_path: str
    davinci_script_path: str
    fcpxml_version: str = "1.10"
    total_duration_seconds: float
    track_count: int = 3
    notes: str | None = None


# ----------------------------------------------------------------------------
# SEO Agent output: YouTube metadata package
# ----------------------------------------------------------------------------

class SEOPackage(BaseModel):
    titles: list[str] = Field(min_length=3, max_length=10)
    description_markdown: str
    chapters: list[tuple[str, str]]  # (timestamp "MM:SS", title)
    tags: list[str] = Field(min_length=10, max_length=30)
    thumbnail_text: str = Field(max_length=40)
    thumbnail_prompt: str
    promo_tweet: str = Field(max_length=280)


# ----------------------------------------------------------------------------
# Top-level GraphState
# ----------------------------------------------------------------------------

def merge_notes(current: str, incoming: str) -> str:
    """Public helper used by CLI when appending author notes between resumes.
    LangGraph reducers via Annotated metadata only fire for TypedDict state;
    this project uses a Pydantic BaseModel state, so merging is explicit.
    """
    if not incoming:
        return current
    if not current:
        return incoming
    return current + "\n---\n" + incoming


class GraphState(BaseModel):
    """LangGraph state. Persisted to MongoDB on every interrupt."""
    episode_id: str
    topic: str
    phase: Phase = Phase.INIT
    created_at: datetime = Field(default_factory=datetime.utcnow)

    script: ScriptSchema | None = None
    prompts: list[PromptBlock] = Field(default_factory=list)
    media_folder: str | None = None  # str so Mongo can serialize trivially
    asset_manifest: AssetManifest | None = None
    timeline_output: TimelineOutput | None = None
    seo_package: SEOPackage | None = None

    author_notes: str = ""  # use merge_notes() helper to append
    error: str | None = None

    def episode_dir(self, root: Path) -> Path:
        return root / self.episode_id


def new_state(topic: str, episode_id: str | None = None) -> GraphState:
    return GraphState(
        episode_id=episode_id or str(uuid4()),
        topic=topic,
        phase=Phase.INIT,
    )
