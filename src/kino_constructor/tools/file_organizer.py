"""Filesystem-side helpers used by the Organizer agent.

Pure mechanics: probe metadata, classify by extension/duration, rename to
the convention `sc{NN}_{type}_{seq}.{ext}`. The LLM in `agents/organizer.py`
is responsible for the *mapping* of files to scenes (semantic step); this
module only deals with bytes on disk.
"""
from __future__ import annotations

import json
import logging
import shutil
import subprocess
from collections.abc import Iterable
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".tiff"}
VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm"}
AUDIO_EXT = {".wav", ".mp3", ".flac", ".aac", ".m4a"}


def classify(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in IMAGE_EXT:
        return "still"
    if ext in VIDEO_EXT:
        # Caller distinguishes "clip" (OpenArt-generated) vs "aroll" (camera).
        # Heuristic: filenames containing "aroll" / "cam" / "rec" are A-Roll.
        name = path.name.lower()
        if any(tok in name for tok in ("aroll", "_cam", "rec_", "interview")):
            return "aroll"
        return "clip"
    if ext in AUDIO_EXT:
        return "audio"
    return "other"


def ffprobe(path: Path) -> dict[str, Any]:
    """Return a flat dict of duration/width/height/codec/container.

    Returns empty dict if ffprobe is unavailable (e.g. in CI without ffmpeg).
    """
    if shutil.which("ffprobe") is None:
        logger.debug("ffprobe not in PATH; skipping probe of %s", path)
        return {}
    try:
        out = subprocess.check_output(
            [
                "ffprobe", "-v", "error", "-print_format", "json",
                "-show_format", "-show_streams", str(path),
            ],
            stderr=subprocess.PIPE,
            timeout=20,
        )
    except subprocess.CalledProcessError as e:
        stderr_tail = (e.stderr or b"").decode("utf-8", "replace")[-200:]
        logger.warning("ffprobe non-zero exit on %s: %s", path, stderr_tail)
        return {}
    except (subprocess.TimeoutExpired, subprocess.SubprocessError, OSError) as e:
        logger.warning("ffprobe error on %s: %s", path, e)
        return {}
    try:
        data = json.loads(out)
    except json.JSONDecodeError as e:
        logger.warning("ffprobe returned invalid JSON for %s: %s", path, e)
        return {}

    fmt = data.get("format", {})
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)

    return {
        "duration_seconds": float(fmt.get("duration") or 0) or None,
        "width": (video or {}).get("width"),
        "height": (video or {}).get("height"),
        "codec": (video or {}).get("codec_name"),
        "container": fmt.get("format_name"),
    }


def scan_folder(folder: Path) -> list[dict[str, Any]]:
    """Walk the folder; return a list of un-mapped asset records."""
    if not folder.exists():
        raise FileNotFoundError(folder)
    records: list[dict[str, Any]] = []
    for p in sorted(folder.rglob("*")):
        if not p.is_file() or p.name.startswith("."):
            continue
        kind = classify(p)
        if kind == "other":
            continue
        rec = {"original_path": str(p), "asset_type": kind}
        rec.update(ffprobe(p))
        records.append(rec)
    return records


def rename_assets(
    folder: Path,
    mapping: Iterable[dict[str, Any]],
    *,
    dry_run: bool = False,
) -> list[tuple[Path, Path]]:
    """Rename files to sc{NN}_{type}_{seq}.{ext}.

    `mapping` items must include: original_path, scene_id, asset_type, sequence.

    Raises:
        ValueError: if two mapping entries resolve to the same target path
            (would silently clobber).
        FileExistsError: if the target already exists on disk and is not the
            same file as the source.
    """
    moves: list[tuple[Path, Path]] = []
    seen_targets: set[Path] = set()
    for rec in mapping:
        src = Path(rec["original_path"])
        scene_id = rec["scene_id"]
        # scene_id like "sc01" → keep as is
        new_name = f"{scene_id}_{rec['asset_type']}_{rec['sequence']:02d}{src.suffix.lower()}"
        dst = folder / new_name
        if dst in seen_targets:
            raise ValueError(
                f"Duplicate target name from Organizer mapping: {dst}. "
                f"Two assets cannot share scene_id+asset_type+sequence."
            )
        seen_targets.add(dst)
        moves.append((src, dst))
        if not dry_run and src != dst:
            if dst.exists():
                raise FileExistsError(f"Refusing to overwrite existing {dst}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
    return moves
