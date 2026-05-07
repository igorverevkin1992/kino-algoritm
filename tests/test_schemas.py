"""Pydantic schema sanity checks."""
from __future__ import annotations

from kino_constructor.graph.state import (
    GraphState,
    Phase,
    PromptBlock,
    SEOPackage,
    new_state,
)


def test_new_state_defaults():
    s = new_state("Test topic")
    assert s.phase == Phase.INIT
    assert s.script is None
    assert s.episode_id


def test_graph_state_roundtrip(sample_script):
    s = new_state("X")
    s.script = sample_script
    raw = s.model_dump_json()
    s2 = GraphState.model_validate_json(raw)
    assert s2.script and s2.script.scenes[0].scene_id == "sc01"


def test_prompt_block_defaults():
    b = PromptBlock(
        scene_id="sc01",
        visual_type="still",
        positive="constructivist portrait, chiaroscuro, tungsten 3200K",
        negative="neon, cyberpunk, plastic skin, glossy, HDR glow, lens flare, anime, watermark",
    )
    assert b.aspect_ratio == "16:9"
    assert b.iterations_recommended == 4
    assert b.prompt_id  # auto-generated


def test_seo_package_min_lengths():
    pkg = SEOPackage(
        titles=["A", "B", "C"],
        description_markdown="Hello.",
        chapters=[("00:00", "Intro")],
        tags=[f"tag{i}" for i in range(10)],
        thumbnail_text="GO",
        thumbnail_prompt="constructivist poster, red on black",
        promo_tweet="check it: {link}",
    )
    assert len(pkg.tags) >= 10
