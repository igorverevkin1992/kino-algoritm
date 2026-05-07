"""Tests for tools/file_organizer.py."""
from __future__ import annotations

from pathlib import Path

from kino_constructor.tools.file_organizer import (
    classify,
    rename_assets,
    scan_folder,
)


def test_classify_extensions(tmp_path):
    assert classify(tmp_path / "x.png") == "still"
    assert classify(tmp_path / "x.mp4") == "clip"
    assert classify(tmp_path / "interview_aroll.mp4") == "aroll"
    assert classify(tmp_path / "x.wav") == "audio"
    assert classify(tmp_path / "x.txt") == "other"


def test_scan_folder_skips_dotfiles_and_others(tmp_path):
    (tmp_path / "a.png").write_bytes(b"\x00")
    (tmp_path / ".DS_Store").write_bytes(b"")
    (tmp_path / "notes.txt").write_text("ignore me")
    records = scan_folder(tmp_path)
    assert {Path(r["original_path"]).name for r in records} == {"a.png"}


def test_rename_assets_dry_run(tmp_path):
    src = tmp_path / "raw_42.png"
    src.write_bytes(b"\x00")
    moves = rename_assets(
        tmp_path,
        [{"original_path": str(src), "scene_id": "sc01",
          "asset_type": "still", "sequence": 1}],
        dry_run=True,
    )
    assert moves[0][1].name == "sc01_still_01.png"
    assert src.exists()  # not moved


def test_rename_assets_actual(tmp_path):
    src = tmp_path / "raw.mp4"
    src.write_bytes(b"\x00")
    moves = rename_assets(
        tmp_path,
        [{"original_path": str(src), "scene_id": "sc02",
          "asset_type": "clip", "sequence": 3}],
        dry_run=False,
    )
    assert not src.exists()
    assert moves[0][1].name == "sc02_clip_03.mp4"
    assert moves[0][1].exists()


def test_rename_collisions_raise(tmp_path):
    """Two mapping entries → same target name must raise, not clobber."""
    import pytest
    a = tmp_path / "a.png"
    b = tmp_path / "b.png"
    a.write_bytes(b"A")
    b.write_bytes(b"B")
    mapping = [
        {"original_path": str(a), "scene_id": "sc01", "asset_type": "still", "sequence": 1},
        {"original_path": str(b), "scene_id": "sc01", "asset_type": "still", "sequence": 1},
    ]
    with pytest.raises(ValueError, match="Duplicate target name"):
        rename_assets(tmp_path, mapping, dry_run=True)


def test_rename_refuses_to_overwrite_existing(tmp_path):
    import pytest
    src = tmp_path / "raw.png"
    existing = tmp_path / "sc01_still_01.png"
    src.write_bytes(b"A")
    existing.write_bytes(b"OLD")
    with pytest.raises(FileExistsError):
        rename_assets(
            tmp_path,
            [{"original_path": str(src), "scene_id": "sc01",
              "asset_type": "still", "sequence": 1}],
            dry_run=False,
        )
    assert existing.read_bytes() == b"OLD"  # untouched
