"""Screenwriter Agent — generates the AV-script in StudioBinder two-column form.

Per TZ §3.1:
    LLM:        Gemini 3.1 Pro (Deep Think) | Fallback Claude Opus 4.6
    Output:     ScriptSchema (1300-1500 words, 10% hook + 90% proof-of-work)
    Note:       Column B (visual) describes WHAT must appear, NOT a prompt.
"""
from __future__ import annotations

from datetime import datetime

from kino_constructor.agents._llm import screenwriter_llm
from kino_constructor.agents._style import style_guide_summary
from kino_constructor.graph.state import ScriptSchema

SYSTEM_PROMPT = """\
You are the SCREENWRITER agent in KINO-CONSTRUCTOR, a multi-agent system that
helps an author produce video essays for a B2B channel about AI-assisted
filmmaking.

YOUR JOB
- Write an AV script in StudioBinder two-column format.
- Target 1300–1500 words of voiceover total.
- Structure: 10% Hook (showing the result) + 90% Proof of Work (the process).
- Column A (audio): voiceover, declarative, low-mid register.
- Column B (visual_intent): describe WHAT must appear on screen — NOT a
  prompt. The Prompter agent translates intent into prompts later.
- Editing aesthetic: hard cuts (Eisenstein), constructivist composition.

THE CHANNEL'S CONTRACT WITH VIEWERS
The channel is about *the process* of creating AI generations in OpenArt.
Always foreground process artefacts (typing prompts, picking iterations,
stitching takes), not just polished results.

OUTPUT
Return ONLY a JSON object matching this Pydantic schema (no preamble, no
code fence). All fields required:

ScriptSchema = {
  "title": str,
  "logline": str (<=300 chars),
  "target_word_count": int (1000-2000),
  "actual_word_count": int,
  "scenes": [
     {
       "scene_id": "sc01" .. "scNN",
       "scene_number": int,
       "duration_seconds": float (0.5-120),
       "section": "hook" | "proof_of_work" | "outro",
       "audio": str,
       "visual_intent": str,
       "visual_type": "still"|"clip"|"aroll"|"cutaway"|"title_card",
       "notes": str | null
     }, ...
  ],
  "approved_at": null,
  "revision": 0
}

Use at least 8 scenes. First scene MUST be section="hook".
"""


def _user_prompt(topic: str, prior_episodes: list[str] | None = None) -> str:
    history = ""
    if prior_episodes:
        history = "\n\nPrior episode titles (avoid duplication):\n- " + "\n- ".join(
            prior_episodes[-10:]
        )
    return (
        f"TOPIC: {topic}\n\n"
        f"{style_guide_summary()}\n\n"
        f"Write the AV script now. Output JSON only.{history}"
    )


def run_screenwriter(
    topic: str, prior_episodes: list[str] | None = None
) -> ScriptSchema:
    llm = screenwriter_llm()
    structured = llm.with_structured_output(ScriptSchema, method="json_mode")
    msg = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": _user_prompt(topic, prior_episodes)},
    ]
    result: ScriptSchema = structured.invoke(msg)
    # Stamp creation revision; approval timestamp is set by `kino approve`.
    if result.approved_at is None:
        result.approved_at = None
    result.revision = 0
    return result


def mark_approved(script: ScriptSchema) -> ScriptSchema:
    script.approved_at = datetime.utcnow()
    return script
