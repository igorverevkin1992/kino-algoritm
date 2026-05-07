"""Tests for tools/resolve_bridge.py — FCPXML structure and templating."""
from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree as ET

from kino_constructor.tools.resolve_bridge import (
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
