"""SEO & Metadata Agent — YouTube package generator.

Per TZ §3.5:
    LLM:        Claude 4.6 Sonnet
    Tools:      web_search (Anthropic native tool, optional)
    Output:     SEOPackage
"""
from __future__ import annotations

import json
from typing import Any

from kino_constructor.agents._llm import seo_llm
from kino_constructor.graph.state import ScriptSchema, SEOPackage

SYSTEM_PROMPT = """\
You are the SEO & METADATA agent for KINO-CONSTRUCTOR.

GIVEN a finalised AV script, produce a YouTube metadata package.

CONSTRAINTS
- Titles: 5–7 distinct variants, each <=70 chars, front-loaded keywords.
- Description: ~250 words, with explicit chapter timestamps (MM:SS).
- Tags: 15–20, lowercase, English, no stuffing.
- Thumbnail text: 2–4 words MAX, in caps.
- Thumbnail prompt: ready to paste into OpenArt, constructivist style
  (chiaroscuro, tungsten 3200K, dutch angle, industrial gray, pure red).
- Promo tweet: <=280 chars, hook + 1 line + link placeholder "{link}".

OUTPUT
Return JSON ONLY:
{
  "titles": [str, ...],
  "description_markdown": str,
  "chapters": [["MM:SS","title"], ...],
  "tags": [str, ...],
  "thumbnail_text": str,
  "thumbnail_prompt": str,
  "promo_tweet": str
}
"""


def _user_prompt(script: ScriptSchema) -> str:
    scene_summary = "\n".join(
        f"- {s.scene_id} [{s.section}] {s.duration_seconds:.1f}s: {s.audio[:120]}"
        for s in script.scenes
    )
    return (
        f"TITLE: {script.title}\n"
        f"LOGLINE: {script.logline}\n"
        f"WORD COUNT: {script.actual_word_count}\n\n"
        f"SCENE FLOW:\n{scene_summary}\n\n"
        f"Generate the metadata package now (JSON only)."
    )


def _coerce_chapters(value: Any) -> list[tuple[str, str]]:
    """LLMs sometimes emit list[dict] or list[list]; normalise to tuples."""
    out: list[tuple[str, str]] = []
    for item in value or []:
        if isinstance(item, dict):
            ts = item.get("timestamp") or item.get("time") or item.get(0)
            title = item.get("title") or item.get("name") or item.get(1)
            if ts and title:
                out.append((str(ts), str(title)))
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            out.append((str(item[0]), str(item[1])))
    return out


def run_seo(script: ScriptSchema) -> SEOPackage:
    llm = seo_llm()
    response = llm.invoke(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _user_prompt(script)},
        ]
    )
    raw = response.content if hasattr(response, "content") else str(response)
    text = raw if isinstance(raw, str) else "".join(
        b.get("text", "") for b in raw if isinstance(b, dict)
    )
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"SEO agent returned non-JSON: {text[:200]}") from exc

    data["chapters"] = _coerce_chapters(data.get("chapters"))
    return SEOPackage(**data)
