"""Timeline Assembler Agent — produces FCPXML 1.10 + DaVinci Python script.

Per TZ §3.4:
    LLM:        Claude Opus 4.6 (used to generate optional notes / track plan)
    Input:      AssetManifest + ScriptSchema
    Output:     TimelineOutput (paths to .fcpxml and .py)
"""
from __future__ import annotations

from datetime import datetime, timezone
from importlib.resources import as_file, files
from pathlib import Path

from kino_constructor.config import get_settings
from kino_constructor.graph.state import (
    AssetManifest,
    ScriptSchema,
    TimelineOutput,
)
from kino_constructor.tools.resolve_bridge import (
    build_fcpxml,
    render_davinci_script,
    total_duration,
)


def _template_path() -> Path:
    """Resolve the bundled DaVinci template via importlib.resources.

    Materialises to a real path (templates may live inside a zipfile when
    installed from a wheel)."""
    resource = files("kino_constructor.templates").joinpath("davinci_assemble.py.tmpl")
    with as_file(resource) as concrete:
        return Path(concrete)


def run_assembler(
    *,
    episode_id: str,
    script: ScriptSchema,
    manifest: AssetManifest,
) -> TimelineOutput:
    settings = get_settings()
    out_dir = settings.projects_root / episode_id / "timeline"
    out_dir.mkdir(parents=True, exist_ok=True)

    fcpxml_path = build_fcpxml(
        title=script.title,
        script=script,
        manifest=manifest,
        output_path=out_dir / f"{episode_id}.fcpxml",
    )

    # Resolve script: clip names preserved in script order.
    by_scene: dict[str, list] = {}
    for e in manifest.assets:
        by_scene.setdefault(e.scene_id, []).append(e)
    ordered_names: list[str] = []
    for scene in script.scenes:
        for e in sorted(by_scene.get(scene.scene_id, []), key=lambda x: x.sequence):
            ordered_names.append(Path(e.renamed_path).name)

    davinci_script_path = render_davinci_script(
        template_path=_template_path(),
        episode_id=episode_id,
        project_name=f"kino-{episode_id[:8]}",
        timeline_name=script.title,
        media_folder=Path(manifest.media_folder),
        clip_names_in_order=ordered_names,
        output_path=out_dir / "assemble_in_resolve.py",
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )

    return TimelineOutput(
        fcpxml_path=str(fcpxml_path),
        davinci_script_path=str(davinci_script_path),
        fcpxml_version="1.10",
        total_duration_seconds=total_duration(manifest, script),
        track_count=3,
        notes="Assembly cut: import FCPXML for any NLE, or run the Python "
              "script with Resolve open for a one-click timeline.",
    )
