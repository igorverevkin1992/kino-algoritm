"""Prompter Agent — converts visual_intent into ready-to-paste OpenArt prompts.

Per TZ §3.2:
    LLM:        Claude 4.6 Sonnet
    Input:      Approved ScriptSchema (column B: visual_intent) + Style Guide
    Output:     list[PromptBlock] grouped by scene with negative prompts
"""
from __future__ import annotations

import logging

from pydantic import BaseModel, Field

from kino_constructor.agents._llm import prompter_llm
from kino_constructor.agents._style import load_style_guide, style_guide_summary
from kino_constructor.graph.state import PromptBlock, Scene, ScriptSchema
from kino_constructor.memory.prompt_library import load_few_shot_examples

logger = logging.getLogger(__name__)


class PromptBatch(BaseModel):
    """Container for `with_structured_output` — Anthropic/Google APIs require
    a single BaseModel, not `list[BaseModel]`."""
    blocks: list[PromptBlock] = Field(default_factory=list)

SYSTEM_PROMPT = """\
You are the PROMPTER agent in KINO-CONSTRUCTOR.

YOUR JOB
- Convert each visual scene of the AV script into a ready-to-paste OpenArt
  prompt. The author copies these prompts into OpenArt manually.
- Use ONLY vocabulary compatible with the constructivist style guide.
- Each prompt MUST have a `positive` and a `negative` block.
- Prompts must be robust to model variation (FLUX, SDXL Lightning).
- Skip scenes with visual_type == "aroll" (those are filmed, not generated).

OUTPUT
Return ONLY a JSON object {"blocks": [...]} where each entry matches:
{
  "scene_id": str,
  "visual_type": "still"|"clip"|"cutaway"|"title_card",
  "positive": str (>=20 chars, English, comma-separated descriptors),
  "negative": str,
  "aspect_ratio": "16:9" | "1:1" | "9:16",
  "suggested_model": "FLUX.1 [pro]" | "SDXL Lightning",
  "iterations_recommended": int (1-16)
}

QUALITY BAR
- Avoid filler ("beautiful", "stunning", "high-quality").
- Anchor lighting (e.g. "tungsten 3200K key, hard rim, negative fill").
- Anchor composition (e.g. "dutch angle, rule-of-thirds, geometric overlay").
- Always include the full forbidden list in `negative`.
"""


def _few_shot_block(visual_type: str) -> str:
    examples = load_few_shot_examples(visual_type=visual_type, limit=3)
    if not examples:
        return ""
    lines = ["EXAMPLES of prompts the author previously accepted unchanged:"]
    for i, ex in enumerate(examples, 1):
        lines.append(f"  [{i}] +: {ex['positive']}")
        lines.append(f"      -: {ex['negative']}")
    return "\n".join(lines)


def _user_prompt(visual_scenes: list[Scene]) -> str:
    sg = load_style_guide()
    forbidden = ", ".join(sg["vocabulary"]["negative"])
    scene_block = "\n".join(
        f"- {s.scene_id} [{s.visual_type}] ({s.duration_seconds}s): {s.visual_intent}"
        for s in visual_scenes
    )
    # Pull few-shot examples for every distinct visual_type in the script,
    # not just the first one — keeps the in-context exemplars diverse.
    distinct_types = {s.visual_type for s in visual_scenes}
    few_shot_blocks = "\n\n".join(
        block for vt in sorted(distinct_types)
        if (block := _few_shot_block(vt))
    )
    return (
        f"{style_guide_summary()}\n\n"
        f"FORBIDDEN (must appear in every negative): {forbidden}\n\n"
        f"SCENES TO PROMPT:\n{scene_block}\n\n"
        f"{few_shot_blocks}\n\n"
        f"Produce a JSON object {{\"blocks\": [...]}} with one entry per scene."
    )


def _ensure_negative_terms(text: str, required: list[str]) -> str:
    missing = [w for w in required if w.lower() not in text.lower()]
    if not missing:
        return text
    return text.rstrip(", ") + ", " + ", ".join(missing)


def run_prompter(script: ScriptSchema) -> list[PromptBlock]:
    visual_scenes = [s for s in script.scenes if s.visual_type != "aroll"]
    if not visual_scenes:
        return []

    sg = load_style_guide()
    required_neg = sg["vocabulary"]["negative"]

    llm = prompter_llm()
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": _user_prompt(visual_scenes)},
    ]
    # Wrap list in PromptBatch container — providers require a single class.
    structured = llm.with_structured_output(PromptBatch)
    batch: PromptBatch = structured.invoke(messages)
    blocks = _validate_coverage(batch.blocks, visual_scenes)

    # Defensive: ensure forbidden vocabulary always appears in `negative`.
    for b in blocks:
        b.negative = _ensure_negative_terms(b.negative, required_neg)
    return blocks


def _validate_coverage(
    blocks: list[PromptBlock], visual_scenes: list[Scene]
) -> list[PromptBlock]:
    """Reject duplicate scene_ids; raise if any non-aroll scene is missing.

    The Prompter's contract is exactly one block per visual scene. If the
    LLM emits duplicates we keep only the first block per scene_id and log
    a warning. If a scene is uncovered we fail loudly — Assembler would
    otherwise produce a timeline with silent gaps.
    """
    expected = {s.scene_id for s in visual_scenes}
    seen: set[str] = set()
    deduped: list[PromptBlock] = []
    for b in blocks:
        if b.scene_id in seen:
            logger.warning(
                "Prompter emitted duplicate block for %s — keeping first occurrence.",
                b.scene_id,
            )
            continue
        if b.scene_id not in expected:
            logger.warning(
                "Prompter emitted block for unknown scene_id %s — discarding.",
                b.scene_id,
            )
            continue
        seen.add(b.scene_id)
        deduped.append(b)
    missing = expected - seen
    if missing:
        raise RuntimeError(
            f"Prompter did not return blocks for visual scenes: {sorted(missing)}. "
            f"Re-run `kino approve --stage script` to retry."
        )
    return deduped


def render_prompts_markdown(
    script: ScriptSchema, prompts: list[PromptBlock]
) -> str:
    """Author-facing markdown grouped by scene — for fast copy-paste."""
    by_scene: dict[str, Scene] = {s.scene_id: s for s in script.scenes}
    out = [f"# Prompts: {script.title}\n"]
    for p in prompts:
        scene = by_scene.get(p.scene_id)
        intent = scene.visual_intent if scene else "(scene missing)"
        out.append(f"## {p.scene_id} — {p.visual_type} ({p.aspect_ratio})")
        out.append(f"_intent_: {intent}\n")
        out.append(f"**Model**: {p.suggested_model} · "
                   f"**Iterations**: {p.iterations_recommended}\n")
        out.append("**Positive**:\n```\n" + p.positive + "\n```")
        out.append("**Negative**:\n```\n" + p.negative + "\n```\n")
    return "\n".join(out)
