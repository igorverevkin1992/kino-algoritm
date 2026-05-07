"""Episode artefact I/O (disk side).

LangGraph keeps the canonical state in MongoDB. We additionally write
human-readable artefacts (`script.json`, `prompts.md`, `manifest.json`,
`seo.json`) to disk so the author can edit them between interrupts.

`load_disk_overrides()` is invoked by the CLI before resuming the graph,
so file edits override MongoDB state.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from kino_constructor.config import get_settings
from kino_constructor.graph.state import (
    AssetManifest,
    GraphState,
    PromptBlock,
    ScriptSchema,
    SEOPackage,
)

logger = logging.getLogger(__name__)


def _episode_dir(episode_id: str) -> Path:
    return get_settings().projects_root / episode_id


def _dump(obj: Any) -> Any:
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json")
    return obj


def write_artefacts(state: GraphState) -> None:
    """Mirror current state to disk for the author to read/edit."""
    d = _episode_dir(state.episode_id)
    d.mkdir(parents=True, exist_ok=True)

    if state.script is not None:
        (d / "script.json").write_text(
            json.dumps(_dump(state.script), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    if state.prompts:
        from kino_constructor.agents.prompter import render_prompts_markdown
        if state.script is not None:
            (d / "prompts.md").write_text(
                render_prompts_markdown(state.script, state.prompts),
                encoding="utf-8",
            )
        (d / "prompts.json").write_text(
            json.dumps([_dump(p) for p in state.prompts], indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    if state.asset_manifest is not None:
        (d / "manifest.json").write_text(
            json.dumps(_dump(state.asset_manifest), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    if state.seo_package is not None:
        (d / "seo.json").write_text(
            json.dumps(_dump(state.seo_package), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    (d / "_meta.json").write_text(
        json.dumps(
            {
                "episode_id": state.episode_id,
                "topic": state.topic,
                "phase": state.phase.value,
                "saved_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def load_disk_overrides(state: GraphState) -> dict[str, Any]:
    """If author edited script.json/prompts.json/manifest.json on disk,
    pull the changes back into state before resuming the graph.
    """
    d = _episode_dir(state.episode_id)
    overrides: dict[str, Any] = {}

    s = d / "script.json"
    if s.exists():
        try:
            overrides["script"] = ScriptSchema.model_validate_json(
                s.read_text(encoding="utf-8")
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("script.json override skipped (parse error): %s", exc)

    p = d / "prompts.json"
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            edited = [PromptBlock.model_validate(b) for b in data]
            edited_ids = {b.prompt_id for b in edited}
            kept = [b for b in state.prompts if b.prompt_id not in edited_ids]
            if kept:
                logger.info(
                    "prompts.json: kept %d block(s) from state not present in disk file",
                    len(kept),
                )
            overrides["prompts"] = edited + kept
        except Exception as exc:  # noqa: BLE001
            logger.warning("prompts.json override skipped (parse error): %s", exc)

    m = d / "manifest.json"
    if m.exists():
        try:
            overrides["asset_manifest"] = AssetManifest.model_validate_json(
                m.read_text(encoding="utf-8")
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("manifest.json override skipped (parse error): %s", exc)

    seo = d / "seo.json"
    if seo.exists():
        try:
            overrides["seo_package"] = SEOPackage.model_validate_json(
                seo.read_text(encoding="utf-8")
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("seo.json override skipped (parse error): %s", exc)

    return overrides
