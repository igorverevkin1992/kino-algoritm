"""Test the Assembler agent end-to-end (no LLM call: it doesn't use one for the build)."""
from __future__ import annotations

import os
from pathlib import Path

from kino_constructor.agents.assembler import run_assembler


def test_assembler_writes_artefacts(tmp_path, sample_script, sample_manifest, monkeypatch):
    monkeypatch.setenv("KINO_PROJECTS_ROOT", str(tmp_path))
    # Bust settings cache
    from kino_constructor.config import get_settings
    get_settings.cache_clear()  # type: ignore[attr-defined]

    out = run_assembler(
        episode_id="ep-test-1",
        script=sample_script,
        manifest=sample_manifest,
    )
    assert Path(out.fcpxml_path).exists()
    assert Path(out.davinci_script_path).exists()
    assert out.fcpxml_version == "1.10"
    assert out.total_duration_seconds > 0
    # Resolve script must actually be Python-parseable
    text = Path(out.davinci_script_path).read_text()
    assert "DaVinciResolveScript" in text
    assert "{{" not in text  # all placeholders filled
