"""DaVinci Resolve bridge.

Two outputs:
1. FCPXML 1.10 — universal exchange, importable into Resolve, Premiere, FCP.
2. A Python script tailored for Resolve's Scripting API — for hands-free
   assembly when Resolve is open on the workstation.

The FCPXML is generated locally without any external dependency, so the
Assembler agent can run in CI / on a server.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from kino_constructor.graph.state import AssetManifest, ScriptSchema

FCPXML_VERSION = "1.10"
DEFAULT_FRAMERATE = 25  # PAL; matches typical EU video-essay channels
TIMEBASE = 25  # frames-per-second base


def _seconds_to_rational(seconds: float, fps: int = TIMEBASE) -> str:
    frames = max(1, round(seconds * fps))
    return f"{frames}/{fps}s"


def build_fcpxml(
    *,
    title: str,
    script: ScriptSchema,
    manifest: AssetManifest,
    output_path: Path,
    fps: int = DEFAULT_FRAMERATE,
) -> Path:
    """Emit a minimal-but-valid FCPXML 1.10 file."""
    fcpxml = ET.Element("fcpxml", attrib={"version": FCPXML_VERSION})
    resources = ET.SubElement(fcpxml, "resources")

    # Single format resource (16:9 1080p @ fps).
    fmt_id = "r0"
    ET.SubElement(
        resources,
        "format",
        attrib={
            "id": fmt_id,
            "name": "FFVideoFormat1080p" + str(fps),
            "frameDuration": f"1/{fps}s",
            "width": "1920",
            "height": "1080",
        },
    )

    # One asset per file in the manifest, in script order.
    assets_by_scene: dict[str, list] = {}
    for entry in manifest.assets:
        assets_by_scene.setdefault(entry.scene_id, []).append(entry)

    asset_id = 0
    asset_refs: list[tuple[str, float, str]] = []  # (asset_id, dur, name)
    for scene in script.scenes:
        scene_assets = assets_by_scene.get(scene.scene_id, [])
        for entry in sorted(scene_assets, key=lambda e: e.sequence):
            asset_id += 1
            aid = f"a{asset_id}"
            dur = entry.duration_seconds or scene.duration_seconds
            ET.SubElement(
                resources,
                "asset",
                attrib={
                    "id": aid,
                    "name": Path(entry.renamed_path).stem,
                    "src": "file://" + entry.renamed_path,
                    "hasVideo": "1" if entry.asset_type != "audio" else "0",
                    "hasAudio": "1" if entry.asset_type in {"aroll", "audio", "clip"} else "0",
                    "duration": _seconds_to_rational(dur, fps),
                    "format": fmt_id,
                },
            )
            asset_refs.append((aid, dur, Path(entry.renamed_path).stem))

    library = ET.SubElement(fcpxml, "library")
    event = ET.SubElement(library, "event", attrib={"name": title})
    project = ET.SubElement(event, "project", attrib={"name": title})
    sequence = ET.SubElement(
        project,
        "sequence",
        attrib={
            "format": fmt_id,
            "duration": _seconds_to_rational(
                sum(d for _, d, _ in asset_refs), fps
            ),
            "tcStart": "0s",
            "tcFormat": "NDF",
        },
    )
    spine = ET.SubElement(sequence, "spine")

    offset = 0.0
    for aid, dur, name in asset_refs:
        ET.SubElement(
            spine,
            "asset-clip",
            attrib={
                "ref": aid,
                "name": name,
                "offset": _seconds_to_rational(offset, fps),
                "duration": _seconds_to_rational(dur, fps),
                "start": "0s",
            },
        )
        offset += dur

    output_path.parent.mkdir(parents=True, exist_ok=True)
    tree = ET.ElementTree(fcpxml)
    ET.indent(tree, space="  ")
    tree.write(output_path, encoding="utf-8", xml_declaration=True)
    return output_path


def render_davinci_script(
    *,
    template_path: Path,
    episode_id: str,
    project_name: str,
    timeline_name: str,
    media_folder: Path,
    clip_names_in_order: list[str],
    output_path: Path,
    generated_at: str,
) -> Path:
    """Tiny templating (no Jinja dependency) for the Resolve script."""
    tmpl = template_path.read_text(encoding="utf-8")
    rendered = (
        tmpl.replace("{{episode_id}}", episode_id)
        .replace("{{generated_at}}", generated_at)
        .replace("{{project_name}}", project_name)
        .replace("{{media_folder}}", str(media_folder))
        .replace("{{timeline_name}}", timeline_name)
        .replace("{{clips_json}}", json.dumps(clip_names_in_order, indent=4))
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(rendered, encoding="utf-8")
    return output_path


def total_duration(manifest: AssetManifest, script: ScriptSchema) -> float:
    """Sum durations using actual probed values where available."""
    total = 0.0
    by_scene: dict[str, list[Any]] = {}
    for e in manifest.assets:
        by_scene.setdefault(e.scene_id, []).append(e)
    for scene in script.scenes:
        scene_assets = by_scene.get(scene.scene_id, [])
        if not scene_assets:
            total += scene.duration_seconds
        else:
            total += sum(
                (a.duration_seconds or scene.duration_seconds) for a in scene_assets
            )
    return total
