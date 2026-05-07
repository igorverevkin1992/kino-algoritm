"""Tests for tools/resolve_bridge.py — FCPXML structure and templating."""
from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree as ET

from kino_constructor.graph.state import AssetEntry, AssetManifest
from kino_constructor.tools.resolve_bridge import (
    _file_uri,
    build_fcpxml,
    render_davinci_script,
    total_duration,
)


def test_fcpxml_has_required_structure(tmp_path, sample_script, sample_manifest):
    out = tmp_path / "out.fcpxml"
    build_fcpxml(
        title=sample_script.title,
        script=sample_script,
        manifest=sample_manifest,
        output_path=out,
    )
    tree = ET.parse(out)
    root = tree.getroot()
    assert root.tag == "fcpxml"
    assert root.attrib["version"] == "1.10"
    assert root.find("resources") is not None
    assert root.find("resources/format") is not None
    assert len(root.findall("resources/asset")) == len(sample_manifest.assets)
    assert root.find("library/event/project/sequence/spine") is not None
    clips = root.findall("library/event/project/sequence/spine/asset-clip")
    assert len(clips) == len(sample_manifest.assets)


def test_total_duration_uses_probe_values(sample_script, sample_manifest):
    expected = sum(s.duration_seconds for s in sample_script.scenes)
    assert abs(total_duration(sample_manifest, sample_script) - expected) < 0.01


def test_file_uri_encodes_spaces_and_unicode():
    assert _file_uri("/tmp/sc01 still 01.png") == "file:///tmp/sc01%20still%2001.png"
    assert _file_uri("/проекты/sc01.png") == "file:///%D0%BF%D1%80%D0%BE%D0%B5%D0%BA%D1%82%D1%8B/sc01.png"
    # Slashes must NOT be encoded — they are path separators.
    assert "/" in _file_uri("/a/b/c.mp4")


def test_fcpxml_encodes_paths_with_spaces(tmp_path, sample_script):
    media = tmp_path / "media"
    media.mkdir()
    f = media / "sc01_clip with space_01.mp4"
    f.write_bytes(b"\x00")
    manifest = AssetManifest(
        media_folder=str(media),
        assets=[
            AssetEntry(
                original_path=str(f),
                renamed_path=str(f),
                scene_id="sc01",
                asset_type="clip",
                sequence=1,
                duration_seconds=8.0,
                width=1920, height=1080,
                codec="h264", container="mp4",
            ),
        ],
        coverage_report={s.scene_id: (s.scene_id == "sc01") for s in sample_script.scenes},
        missing_scenes=[s.scene_id for s in sample_script.scenes if s.scene_id != "sc01"],
    )
    out = tmp_path / "spaces.fcpxml"
    build_fcpxml(
        title="Spaces", script=sample_script, manifest=manifest, output_path=out,
    )
    asset = ET.parse(out).getroot().find("resources/asset")
    assert asset is not None
    assert "%20" in asset.attrib["src"]
    assert " " not in asset.attrib["src"]


def test_fcpxml_offsets_are_frame_exact(tmp_path, sample_script, sample_manifest):
    out = tmp_path / "frames.fcpxml"
    build_fcpxml(
        title="Frames", script=sample_script, manifest=sample_manifest, output_path=out,
    )
    spine = ET.parse(out).getroot().find("library/event/project/sequence/spine")
    assert spine is not None
    clips = spine.findall("asset-clip")
    # Every offset is an integer-frame rational (or "0s") and equals the
    # cumulative sum of preceding durations — no float drift allowed.
    cumulative_frames = 0
    for clip in clips:
        offset = clip.attrib["offset"]
        if offset == "0s":
            assert cumulative_frames == 0
        else:
            num_str, denom_str = offset.rstrip("s").split("/")
            num = int(num_str)
            denom = int(denom_str)
            assert num == cumulative_frames
            assert denom == 25
        dur = clip.attrib["duration"]
        d_num, _ = dur.rstrip("s").split("/")
        cumulative_frames += int(d_num)


def test_davinci_template_renders(tmp_path):
    from kino_constructor.agents.assembler import _template_path
    tmpl_path = _template_path()
    out = tmp_path / "assemble.py"
    render_davinci_script(
        template_path=tmpl_path,
        episode_id="abc-123",
        project_name="kino-abc12345",
        timeline_name="My Episode",
        media_folder=tmp_path,
        clip_names_in_order=["sc01_still_01.png", "sc02_clip_01.mp4"],
        output_path=out,
        generated_at="2026-05-07T10:00:00Z",
    )
    text = out.read_text()
    assert "kino-abc12345" in text
    assert "sc01_still_01.png" in text
    assert "{{episode_id}}" not in text  # all placeholders replaced
