"""Test write_artefacts / load_disk_overrides round-trip."""
from __future__ import annotations

import json
from pathlib import Path

from kino_constructor.graph.state import new_state


def test_write_and_load_overrides(tmp_path, sample_script, monkeypatch):
    monkeypatch.setenv("KINO_PROJECTS_ROOT", str(tmp_path))
    # autouse fixture in conftest.py clears the Settings cache.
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


def test_prompts_json_merge_preserves_unedited_blocks(tmp_path, sample_script, monkeypatch):
    """If author trims prompts.json, blocks with unknown prompt_id stay in state."""
    monkeypatch.setenv("KINO_PROJECTS_ROOT", str(tmp_path))
    from kino_constructor.graph.state import PromptBlock, new_state
    from kino_constructor.persistence import load_disk_overrides, write_artefacts

    state = new_state("Topic")
    state.script = sample_script
    state.prompts = [
        PromptBlock(
            scene_id="sc01", visual_type="still",
            positive="constructivist composition, tungsten 3200K key, dutch angle",
            negative="neon, watermark", aspect_ratio="16:9",
            suggested_model="FLUX.1 [pro]", iterations_recommended=4,
        ),
        PromptBlock(
            scene_id="sc03", visual_type="cutaway",
            positive="grid of generations, three highlighted in red border",
            negative="neon, watermark", aspect_ratio="16:9",
            suggested_model="FLUX.1 [pro]", iterations_recommended=3,
        ),
    ]
    write_artefacts(state)

    pjson = Path(tmp_path) / state.episode_id / "prompts.json"
    data = json.loads(pjson.read_text())
    # Author keeps only the first block on disk.
    pjson.write_text(json.dumps([data[0]], indent=2))

    overrides = load_disk_overrides(state)
    merged_ids = {b.prompt_id for b in overrides["prompts"]}
    # The disk block is present AND the missing one is preserved.
    assert state.prompts[0].prompt_id in merged_ids
    assert state.prompts[1].prompt_id in merged_ids
    assert len(overrides["prompts"]) == 2
