"""Shared fixtures: minimal valid GraphState artefacts for fast tests."""
from __future__ import annotations

import os

import pytest

# Set safe defaults BEFORE any kino_constructor import.
os.environ.setdefault("GEMINI_API_KEY", "test")
os.environ.setdefault("ANTHROPIC_API_KEY", "test")
os.environ.setdefault("MONGODB_URI", "mongodb://localhost:27017")
os.environ.setdefault("KINO_PROJECTS_ROOT", "./.tmp_projects")
# Leave KINO_STYLE_GUIDE unset — the package-bundled style_guide.yaml is used.


@pytest.fixture(autouse=True)
def _reset_settings_cache():
    """Prevent cross-test pollution of the lru_cache'd Settings singleton."""
    from kino_constructor.config import get_settings
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def sample_script():
    from kino_constructor.graph.state import Scene, ScriptSchema
    return ScriptSchema(
        title="Character Consistency in OpenArt",
        logline="A two-week sprint testing whether constructivist character sheets survive 8 generations.",
        target_word_count=1400,
        actual_word_count=1380,
        scenes=[
            Scene(
                scene_id="sc01", scene_number=1, duration_seconds=8.0,
                section="hook", audio="Two weeks. Eight generations. One face.",
                visual_intent="Three portrait stills side by side, identical lighting.",
                visual_type="still",
            ),
            Scene(
                scene_id="sc02", scene_number=2, duration_seconds=14.0,
                section="proof_of_work",
                audio="The author types the seed prompt into OpenArt.",
                visual_intent="Screencast of OpenArt UI, hand on keyboard.",
                visual_type="aroll",
            ),
            Scene(
                scene_id="sc03", scene_number=3, duration_seconds=10.0,
                section="proof_of_work",
                audio="First batch arrives. Three are usable.",
                visual_intent="Grid of generations, 3 highlighted with red border.",
                visual_type="cutaway",
            ),
            Scene(
                scene_id="sc04", scene_number=4, duration_seconds=12.0,
                section="proof_of_work",
                audio="Iteration with negative prompts to lock the jawline.",
                visual_intent="Closeup of one face, dutch angle, hard rim light.",
                visual_type="still",
            ),
            Scene(
                scene_id="sc05", scene_number=5, duration_seconds=11.0,
                section="proof_of_work",
                audio="Cross-checking against the character sheet.",
                visual_intent="Split screen: sheet on left, generation on right.",
                visual_type="cutaway",
            ),
            Scene(
                scene_id="sc06", scene_number=6, duration_seconds=9.0,
                section="proof_of_work",
                audio="Failure case: the eyes drift.",
                visual_intent="Two stills, eyes circled in red.",
                visual_type="still",
            ),
            Scene(
                scene_id="sc07", scene_number=7, duration_seconds=15.0,
                section="proof_of_work",
                audio="Locking it in with reference image conditioning.",
                visual_intent="Screencast of OpenArt reference upload UI.",
                visual_type="aroll",
            ),
            Scene(
                scene_id="sc08", scene_number=8, duration_seconds=6.0,
                section="outro", audio="Next week: motion.",
                visual_intent="Title card, red on black.",
                visual_type="title_card",
            ),
        ],
    )


@pytest.fixture
def sample_manifest(sample_script, tmp_path):
    from kino_constructor.graph.state import AssetEntry, AssetManifest
    media = tmp_path / "media"
    media.mkdir()
    entries = []
    for scene in sample_script.scenes:
        if scene.visual_type == "title_card":
            ext = ".png"
            atype = "still"
        elif scene.visual_type in {"still", "cutaway"}:
            ext = ".png"
            atype = "still"
        else:
            ext = ".mp4"
            atype = "aroll" if scene.visual_type == "aroll" else "clip"
        f = media / f"{scene.scene_id}_{atype}_01{ext}"
        f.write_bytes(b"\x00")
        entries.append(
            AssetEntry(
                original_path=str(f),
                renamed_path=str(f),
                scene_id=scene.scene_id,
                asset_type=atype,
                sequence=1,
                duration_seconds=scene.duration_seconds,
                width=1920, height=1080,
                codec="h264" if ext == ".mp4" else None,
                container="mov" if ext == ".mp4" else "png",
            )
        )
    return AssetManifest(
        media_folder=str(media),
        assets=entries,
        coverage_report={s.scene_id: True for s in sample_script.scenes},
        missing_scenes=[],
    )
