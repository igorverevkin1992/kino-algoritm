"""Test write_artefacts / load_disk_overrides round-trip."""
from __future__ import annotations

import json
from pathlib import Path

from kino_constructor.graph.state import new_state


def test_write_and_load_overrides(tmp_path, sample_script, monkeypatch):
    monkeypatch.setenv("KINO_PROJECTS_ROOT", str(tmp_path))
    from kino_constructor.config import get_settings
    get_settings.cache_clear()  # type: ignore[attr-defined]

    from kino_constructor.persistence import load_disk_overrides, write_artefacts

    state = new_state("Topic")
    state.script = sample_script
    write_artefacts(state)

    script_file = Path(tmp_path) / state.episode_id / "script.json"
    assert script_file.exists()

    # Author edits the title on disk
    data = json.loads(script_file.read_text())
    data["title"] = "EDITED BY HAND"
    script_file.write_text(json.dumps(data, indent=2))

    overrides = load_disk_overrides(state)
    assert "script" in overrides
    assert overrides["script"].title == "EDITED BY HAND"
