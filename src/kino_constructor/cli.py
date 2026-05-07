"""KINO-CONSTRUCTOR CLI.

Commands:
    kino new --topic "..."                             # start episode
    kino approve --episode <id> --stage script|assets  # quick OK
    kino resume --episode <id> [--media <path>]        # continue after pause
    kino seo --episode <id>                            # regenerate SEO
    kino status                                        # list episodes
    kino feedback --episode <id> --prompt-id <pid> --used-as-is|--edited
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import typer
from rich.console import Console
from rich.table import Table

from kino_constructor.config import get_settings
from kino_constructor.graph.builder import build_graph
from kino_constructor.graph.state import GraphState, Phase, new_state
from kino_constructor.memory.checkpointer import checkpointer
from kino_constructor.memory.mongo import ensure_indexes, episodes
from kino_constructor.memory.prompt_library import save_prompt_outcome
from kino_constructor.observability import init_observability
from kino_constructor.persistence import load_disk_overrides, write_artefacts

app = typer.Typer(help="KINO-CONSTRUCTOR v2.0 — assistant for video-essay production.")
console = Console()


@app.callback()
def _bootstrap() -> None:
    """Run before every command — sets up logging + optional LangSmith."""
    init_observability()


def _config(thread_id: str) -> dict[str, Any]:
    return {"configurable": {"thread_id": thread_id}}


def _persist_episode_index(state: GraphState) -> None:
    """Maintain a denormalised index for `kino status`."""
    episodes().update_one(
        {"episode_id": state.episode_id},
        {
            "$set": {
                "topic": state.topic,
                "phase": state.phase.value,
                "updated_at": datetime.now(timezone.utc),
                "title": state.script.title if state.script else None,
            },
            "$setOnInsert": {"created_at": state.created_at},
        },
        upsert=True,
    )


def _get_state(graph, thread_id: str) -> GraphState:
    snap = graph.get_state(_config(thread_id))
    values = snap.values if hasattr(snap, "values") else snap
    if isinstance(values, GraphState):
        return values
    if isinstance(values, dict):
        return GraphState.model_validate(values)
    raise RuntimeError(f"Unexpected state shape: {type(values)}")


# ---------------------------------------------------------------------------
# kino new
# ---------------------------------------------------------------------------

@app.command("new")
def new_cmd(
    topic: str = typer.Option(..., "--topic", help="Episode topic"),
    episode_id: str | None = typer.Option(None, "--episode-id"),
):
    """Create a new episode: runs Screenwriter, then pauses for approval."""
    ensure_indexes()
    initial = new_state(topic, episode_id=episode_id)
    if episodes().find_one({"episode_id": initial.episode_id}, {"_id": 1}):
        console.print(
            f"[red]Error:[/red] Episode {initial.episode_id} already exists. "
            f"Use [bold]kino resume --episode {initial.episode_id}[/bold] instead."
        )
        raise typer.Exit(code=2)
    cfg = _config(initial.episode_id)

    with checkpointer() as cp:
        graph = build_graph(cp)
        # Stream up to the first interrupt (which is *before* prompter).
        for _ in graph.stream(initial, config=cfg, stream_mode="values"):
            pass
        state = _get_state(graph, initial.episode_id)

    write_artefacts(state)
    _persist_episode_index(state)

    console.print(f"[green]✓[/green] Episode created: [bold]{state.episode_id}[/bold]")
    console.print(f"  Phase: [cyan]{state.phase.value}[/cyan]")
    console.print(f"  Files: {get_settings().projects_root / state.episode_id}")
    console.print(
        "\nNext steps:\n"
        f"  1. Edit [bold]script.json[/bold] if needed\n"
        f"  2. [bold]kino approve --episode {state.episode_id} --stage script[/bold]"
    )


# ---------------------------------------------------------------------------
# kino approve
# ---------------------------------------------------------------------------

@app.command("approve")
def approve_cmd(
    episode_id: str = typer.Option(..., "--episode"),
    stage: str = typer.Option(
        ...,
        "--stage",
        help=(
            "'script' unblocks Prompter and pauses again at MANUAL_WORK; "
            "'assets' unblocks Organizer→Assembler→SEO and runs to END."
        ),
    ),
):
    """Approve the current interrupt and resume until the next pause (or END for stage=assets)."""
    ensure_indexes()
    if stage not in {"script", "assets"}:
        raise typer.BadParameter("stage must be 'script' or 'assets'")

    cfg = _config(episode_id)
    with checkpointer() as cp:
        graph = build_graph(cp)
        state = _get_state(graph, episode_id)

        overrides = load_disk_overrides(state)
        if overrides:
            graph.update_state(cfg, overrides)
            console.print(f"  applied disk overrides: {list(overrides)}")

        if stage == "script" and state.phase != Phase.SCRIPT:
            console.print(
                f"[yellow]Warning:[/] expected phase=script, got {state.phase.value}"
            )
        if stage == "assets" and state.phase != Phase.ORGANIZING:
            console.print(
                f"[yellow]Warning:[/] expected phase=organizing, got {state.phase.value}"
            )

        # Stream until the next interrupt or END.
        for _ in graph.stream(None, config=cfg, stream_mode="values"):
            pass
        state = _get_state(graph, episode_id)

    write_artefacts(state)
    _persist_episode_index(state)
    console.print(
        f"[green]✓[/green] Advanced to phase [cyan]{state.phase.value}[/cyan]"
    )


# ---------------------------------------------------------------------------
# kino resume
# ---------------------------------------------------------------------------

@app.command("resume")
def resume_cmd(
    episode_id: str = typer.Option(..., "--episode"),
    media: Path | None = typer.Option(None, "--media", help="Folder with OpenArt downloads + A-Roll"),
):
    """Resume after the long manual_work pause. Provide --media on the first
    resume after OpenArt; subsequent resumes don't need it."""
    ensure_indexes()
    cfg = _config(episode_id)

    with checkpointer() as cp:
        graph = build_graph(cp)
        state = _get_state(graph, episode_id)

        if (
            state.phase == Phase.MANUAL_WORK
            and media is None
            and not state.media_folder
        ):
            console.print(
                f"[red]Error:[/red] Episode {episode_id} is in MANUAL_WORK and "
                f"requires --media <path> on the first resume."
            )
            raise typer.Exit(code=2)

        update: dict[str, Any] = {}
        if media is not None:
            if not media.exists():
                raise typer.BadParameter(f"Media folder not found: {media}")
            update["media_folder"] = str(media.resolve())

        update.update(load_disk_overrides(state))
        if update:
            graph.update_state(cfg, update)
            console.print(f"  state updated: {list(update)}")

        for _ in graph.stream(None, config=cfg, stream_mode="values"):
            pass
        state = _get_state(graph, episode_id)

    write_artefacts(state)
    _persist_episode_index(state)
    console.print(
        f"[green]✓[/green] Resumed → phase [cyan]{state.phase.value}[/cyan]"
    )


# ---------------------------------------------------------------------------
# kino seo
# ---------------------------------------------------------------------------

@app.command("seo")
def seo_cmd(
    episode_id: str = typer.Option(..., "--episode"),
):
    """Regenerate the SEO package without re-running upstream agents."""
    from kino_constructor.agents.seo_agent import run_seo

    ensure_indexes()
    cfg = _config(episode_id)
    with checkpointer() as cp:
        graph = build_graph(cp)
        state = _get_state(graph, episode_id)
        if state.script is None:
            console.print("[red]Error:[/red] No script for this episode yet.")
            raise typer.Exit(code=1)
        package = run_seo(state.script)
        graph.update_state(cfg, {"seo_package": package})
        state = _get_state(graph, episode_id)
    write_artefacts(state)
    _persist_episode_index(state)
    console.print(f"[green]✓[/green] SEO package regenerated.")


# ---------------------------------------------------------------------------
# kino status
# ---------------------------------------------------------------------------

@app.command("status")
def status_cmd():
    """List all episodes and their current phase."""
    ensure_indexes()
    table = Table(title="kino-constructor episodes")
    table.add_column("episode_id", style="cyan")
    table.add_column("topic")
    table.add_column("phase", style="magenta")
    table.add_column("updated_at")
    for doc in episodes().find({}, {"_id": 0}).sort("updated_at", -1).limit(50):
        table.add_row(
            str(doc.get("episode_id", "?"))[:8],
            (doc.get("topic") or "")[:48],
            str(doc.get("phase", "?")),
            str(doc.get("updated_at", ""))[:19],
        )
    console.print(table)


# ---------------------------------------------------------------------------
# kino feedback
# ---------------------------------------------------------------------------

@app.command("feedback")
def feedback_cmd(
    episode_id: str = typer.Option(..., "--episode"),
    prompt_id: str = typer.Option(..., "--prompt-id"),
    used_as_is: bool = typer.Option(False, "--used-as-is"),
    edited: str | None = typer.Option(None, "--edited", help="Final edited prompt text"),
):
    """Record author's verdict on a prompt; trains the Prompter via few-shot."""
    ensure_indexes()
    cfg = _config(episode_id)
    with checkpointer() as cp:
        graph = build_graph(cp)
        state = _get_state(graph, episode_id)
        if not state.prompts:
            console.print(
                f"[red]Error:[/red] Episode {episode_id} has no prompts yet "
                f"(phase={state.phase.value}). Run [bold]kino approve --stage script[/bold] first."
            )
            raise typer.Exit(code=1)
        block = next((p for p in state.prompts if p.prompt_id == prompt_id), None)
        if block is None:
            console.print(
                f"[red]Error:[/red] prompt_id {prompt_id} not found in episode {episode_id}"
            )
            raise typer.Exit(code=1)
        save_prompt_outcome(
            episode_id=episode_id,
            block=block,
            used_as_is=used_as_is,
            edited_version=edited,
        )
    console.print(f"[green]✓[/green] Recorded feedback for {prompt_id}")


if __name__ == "__main__":
    app()
