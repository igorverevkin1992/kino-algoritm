"""LangGraph nodes — thin wrappers that update GraphState.

Each node calls one agent and returns a partial state update.
The interrupt points are wired in `builder.py`.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from kino_constructor.agents.assembler import run_assembler
from kino_constructor.agents.organizer import run_organizer
from kino_constructor.agents.prompter import run_prompter
from kino_constructor.agents.screenwriter import run_screenwriter
from kino_constructor.agents.seo_agent import run_seo
from kino_constructor.graph.state import GraphState, Phase


def screenwriter_node(state: GraphState) -> dict:
    script = run_screenwriter(state.topic)
    return {"script": script, "phase": Phase.SCRIPT}


def prompter_node(state: GraphState) -> dict:
    if state.script is None:
        raise RuntimeError("Prompter requires an approved script.")
    blocks = run_prompter(state.script)
    return {"prompts": blocks, "phase": Phase.PROMPTS}


def manual_work_marker(state: GraphState) -> dict:
    """Pure marker — phase transition into the long pause."""
    return {"phase": Phase.MANUAL_WORK}


def organizer_node(state: GraphState) -> dict:
    if not state.media_folder:
        raise RuntimeError("Organizer requires media_folder set on resume.")
    if state.script is None:
        raise RuntimeError("Organizer requires the approved script.")
    manifest = run_organizer(Path(state.media_folder), state.script)
    return {"asset_manifest": manifest, "phase": Phase.ORGANIZING}


def assembler_node(state: GraphState) -> dict:
    if state.script is None or state.asset_manifest is None:
        raise RuntimeError("Assembler requires script and asset_manifest.")
    timeline = run_assembler(
        episode_id=state.episode_id,
        script=state.script,
        manifest=state.asset_manifest,
    )
    return {"timeline_output": timeline, "phase": Phase.ASSEMBLY}


def seo_node(state: GraphState) -> dict:
    if state.script is None:
        raise RuntimeError("SEO node requires the approved script.")
    package = run_seo(state.script)
    if state.script.approved_at is None:
        state.script.approved_at = datetime.now(timezone.utc)
    # Phase.SEO is transient — there is no interrupt between assembly and
    # done, so we go straight to DONE on success.
    return {"seo_package": package, "phase": Phase.DONE}
