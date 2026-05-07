"""Asset Organizer Agent — maps downloaded files to scenes.

Per TZ §3.3:
    LLM:        Claude 4.6 Sonnet
    Input:      folder of files from OpenArt + A-Roll + ScriptSchema
    Output:     AssetManifest (renaming + scene mapping + coverage check)
"""
from __future__ import annotations

import json
from pathlib import Path

from kino_constructor.agents._llm import organizer_llm
from kino_constructor.agents._response import parse_json_or_raise
from kino_constructor.graph.state import AssetEntry, AssetManifest, ScriptSchema
from kino_constructor.tools.file_organizer import rename_assets, scan_folder

SYSTEM_PROMPT = """\
You are the ASSET ORGANIZER agent in KINO-CONSTRUCTOR.

GIVEN
- A list of files the author downloaded from OpenArt and recorded as A-Roll.
- The approved AV script with scenes (each scene has scene_id, visual_intent,
  visual_type, duration_seconds).

DO
- For each file decide which scene_id it belongs to. Match by:
  1. visual_type compatibility (still->image, clip->video, aroll->aroll, audio->audio).
  2. proximity of file duration to scene duration (for clips).
  3. visual intent keywords vs file name (very weak signal — use sparingly).
  4. preserve existing per-scene order: assign sequence numbers 1..N starting
     at the first match for each scene.
- Mark unused files with scene_id = "unmapped".

OUTPUT
Return JSON ONLY in this shape:
{
  "assets": [
    {
      "original_path": str,
      "scene_id": "sc01" | ... | "unmapped",
      "asset_type": "still"|"clip"|"aroll"|"audio",
      "sequence": int (>=1)
    }
  ]
}
No commentary, no markdown.
"""


def _build_user_prompt(records: list[dict], script: ScriptSchema) -> str:
    scene_block = "\n".join(
        f"- {s.scene_id} [{s.visual_type}] {s.duration_seconds}s :: {s.visual_intent}"
        for s in script.scenes
    )
    file_block = json.dumps(
        [
            {
                "original_path": r["original_path"],
                "asset_type": r["asset_type"],
                "duration_seconds": r.get("duration_seconds"),
                "width": r.get("width"),
                "height": r.get("height"),
            }
            for r in records
        ],
        indent=2,
    )
    return f"SCENES:\n{scene_block}\n\nFILES:\n{file_block}\n"


def run_organizer(media_folder: Path, script: ScriptSchema) -> AssetManifest:
    records = scan_folder(media_folder)
    if not records:
        return AssetManifest(
            media_folder=str(media_folder),
            assets=[],
            coverage_report={s.scene_id: False for s in script.scenes},
            missing_scenes=[s.scene_id for s in script.scenes],
        )

    llm = organizer_llm()
    response = llm.invoke(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _build_user_prompt(records, script)},
        ]
    )
    decoded = parse_json_or_raise(
        response.content if hasattr(response, "content") else response,
        "Organizer",
    )
    if isinstance(decoded, list):
        mapping = decoded
    elif isinstance(decoded, dict):
        mapping = decoded.get("assets", [])
    else:
        raise RuntimeError(f"Organizer returned unexpected JSON type: {type(decoded)}")

    # Merge LLM mapping with ffprobe metadata to build AssetEntries.
    by_path = {r["original_path"]: r for r in records}
    entries: list[AssetEntry] = []
    rename_input: list[dict] = []
    for m in mapping:
        if m["scene_id"] == "unmapped":
            continue
        meta = by_path.get(m["original_path"], {})
        new_name = (
            f"{m['scene_id']}_{m['asset_type']}_{m['sequence']:02d}"
            f"{Path(m['original_path']).suffix.lower()}"
        )
        renamed = media_folder / new_name
        entries.append(
            AssetEntry(
                original_path=m["original_path"],
                renamed_path=str(renamed),
                scene_id=m["scene_id"],
                asset_type=m["asset_type"],
                sequence=m["sequence"],
                duration_seconds=meta.get("duration_seconds"),
                width=meta.get("width"),
                height=meta.get("height"),
                codec=meta.get("codec"),
                container=meta.get("container"),
            )
        )
        rename_input.append(m)

    # Side-effect: actually rename on disk.
    rename_assets(media_folder, rename_input, dry_run=False)

    coverage = {s.scene_id: False for s in script.scenes}
    for e in entries:
        coverage[e.scene_id] = True
    missing = [sid for sid, ok in coverage.items() if not ok]

    return AssetManifest(
        media_folder=str(media_folder),
        assets=entries,
        coverage_report=coverage,
        missing_scenes=missing,
    )
