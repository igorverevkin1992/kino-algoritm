"""Mock-LLM tests for the Prompter agent."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from kino_constructor.agents import prompter as prompter_mod
from kino_constructor.agents.prompter import (
    PromptBatch,
    _ensure_negative_terms,
    _validate_coverage,
    render_prompts_markdown,
    run_prompter,
)
from kino_constructor.graph.state import PromptBlock, Scene, ScriptSchema


class _StructuredLLM:
    """Mimics `prompter_llm().with_structured_output(PromptBatch).invoke(...)`."""
    def __init__(self, batch: PromptBatch):
        self._batch = batch

    def with_structured_output(self, _schema):
        return self

    def invoke(self, _messages):
        return self._batch


def _aroll_only_script() -> ScriptSchema:
    scenes = [
        Scene(
            scene_id=f"sc{i:02d}",
            scene_number=i,
            duration_seconds=8.0,
            section="hook" if i == 1 else "proof_of_work",
            audio="VO",
            visual_intent="A-Roll",
            visual_type="aroll",
        )
        for i in range(1, 9)
    ]
    return ScriptSchema(
        title="A-Roll only",
        logline="A short test script with no generative scenes.",
        target_word_count=1300,
        actual_word_count=1300,
        scenes=scenes,
    )


def test_run_prompter_returns_empty_for_aroll_only(monkeypatch):
    """run_prompter must short-circuit and never call the LLM when there are
    no visual scenes — otherwise the LLM gets an empty SCENES TO PROMPT block.
    """
    monkeypatch.setattr(
        prompter_mod, "prompter_llm",
        lambda: pytest.fail("prompter_llm should not be invoked for aroll-only script"),
    )
    out = run_prompter(_aroll_only_script())
    assert out == []


def test_run_prompter_skips_aroll_in_visual_set(sample_script, monkeypatch):
    monkeypatch.setattr(prompter_mod, "load_few_shot_examples", lambda **_: [])

    captured: dict = {}

    def _make_llm():
        # Build a batch that mirrors only the non-aroll scenes
        non_aroll = [s for s in sample_script.scenes if s.visual_type != "aroll"]
        blocks = [
            PromptBlock(
                scene_id=s.scene_id,
                visual_type=s.visual_type,
                positive="constructivist composition, tungsten 3200K, dutch angle",
                negative="",
                aspect_ratio="16:9",
                suggested_model="FLUX.1 [pro]",
                iterations_recommended=4,
            )
            for s in non_aroll
        ]
        captured["count"] = len(blocks)
        return _StructuredLLM(PromptBatch(blocks=blocks))

    monkeypatch.setattr(prompter_mod, "prompter_llm", _make_llm)
    out = run_prompter(sample_script)
    expected = [s.scene_id for s in sample_script.scenes if s.visual_type != "aroll"]
    assert [b.scene_id for b in out] == expected
    assert captured["count"] == len(expected)


def test_run_prompter_injects_forbidden_vocabulary(sample_script, monkeypatch):
    monkeypatch.setattr(prompter_mod, "load_few_shot_examples", lambda **_: [])
    non_aroll = [s for s in sample_script.scenes if s.visual_type != "aroll"]
    bad = PromptBatch(
        blocks=[
            PromptBlock(
                scene_id=s.scene_id,
                visual_type=s.visual_type,
                positive="cinematic composition, hard shadows, geometric overlay",
                negative="text",  # missing all forbidden words
                aspect_ratio="16:9",
                suggested_model="FLUX.1 [pro]",
                iterations_recommended=4,
            )
            for s in non_aroll
        ]
    )
    monkeypatch.setattr(prompter_mod, "prompter_llm", lambda: _StructuredLLM(bad))

    out = run_prompter(sample_script)
    for block in out:
        for forbidden in ("neon", "cyberpunk", "plastic skin", "watermark"):
            assert forbidden in block.negative.lower()


def test_ensure_negative_terms_appends_missing():
    result = _ensure_negative_terms("text, watermark", ["neon", "watermark"])
    assert "neon" in result.lower()
    assert result.count("watermark") == 1  # not duplicated


def test_ensure_negative_terms_noop_when_present():
    text = "neon, watermark, glow"
    assert _ensure_negative_terms(text, ["neon", "watermark"]) == text


def test_render_prompts_markdown(sample_script):
    blocks = [
        PromptBlock(
            scene_id="sc01",
            visual_type="still",
            positive="constructivist portrait, tungsten 3200K",
            negative="neon, watermark",
            aspect_ratio="16:9",
            suggested_model="FLUX.1 [pro]",
            iterations_recommended=4,
        ),
    ]
    md = render_prompts_markdown(sample_script, blocks)
    assert "# Prompts:" in md
    assert "sc01" in md
    assert "constructivist portrait" in md
    assert "neon, watermark" in md


def _block(scene_id: str) -> PromptBlock:
    return PromptBlock(
        scene_id=scene_id, visual_type="still",
        positive="constructivist composition tungsten 3200K",
        negative="neon, watermark", aspect_ratio="16:9",
        suggested_model="FLUX.1 [pro]", iterations_recommended=4,
    )


def test_validate_coverage_passes_complete_set():
    scenes = [
        Scene(scene_id=f"sc{i:02d}", scene_number=i, duration_seconds=8.0,
              section="hook" if i == 1 else "proof_of_work",
              audio="VO", visual_intent="X", visual_type="still")
        for i in range(1, 4)
    ]
    blocks = [_block(s.scene_id) for s in scenes]
    out = _validate_coverage(blocks, scenes)
    assert [b.scene_id for b in out] == ["sc01", "sc02", "sc03"]


def test_validate_coverage_dedupes_duplicate_scene_ids():
    scenes = [
        Scene(scene_id="sc01", scene_number=1, duration_seconds=8.0,
              section="hook", audio="VO", visual_intent="X", visual_type="still"),
    ]
    blocks = [_block("sc01"), _block("sc01")]
    out = _validate_coverage(blocks, scenes)
    assert len(out) == 1


def test_validate_coverage_drops_unknown_scene_id():
    scenes = [
        Scene(scene_id="sc01", scene_number=1, duration_seconds=8.0,
              section="hook", audio="VO", visual_intent="X", visual_type="still"),
    ]
    blocks = [_block("sc01"), _block("sc99")]
    out = _validate_coverage(blocks, scenes)
    assert {b.scene_id for b in out} == {"sc01"}


def test_validate_coverage_raises_on_missing_scene():
    scenes = [
        Scene(scene_id=f"sc{i:02d}", scene_number=i, duration_seconds=8.0,
              section="hook" if i == 1 else "proof_of_work",
              audio="VO", visual_intent="X", visual_type="still")
        for i in range(1, 4)
    ]
    blocks = [_block("sc01"), _block("sc02")]
    with pytest.raises(RuntimeError, match=r"sc03"):
        _validate_coverage(blocks, scenes)


def test_render_prompts_markdown_handles_orphan_block(sample_script):
    """If a prompt's scene_id no longer exists in the script (author edit),
    rendering must still succeed with a placeholder."""
    orphan = PromptBlock(
        scene_id="sc99",
        visual_type="still",
        positive="orphaned prompt with proper length descriptors",
        negative="neon",
        aspect_ratio="16:9",
        suggested_model="FLUX.1 [pro]",
        iterations_recommended=2,
    )
    md = render_prompts_markdown(sample_script, [orphan])
    assert "sc99" in md
    assert "scene missing" in md
