"""Mock-LLM tests for the SEO agent."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from kino_constructor.agents import seo_agent as seo_mod
from kino_constructor.graph.state import SEOPackage


class _FakeLLM:
    def __init__(self, content):
        self._content = content

    def invoke(self, _messages):
        return SimpleNamespace(content=self._content)


def _payload():
    return {
        "titles": [f"Title variant {i}" for i in range(5)],
        "description_markdown": "## Hook\n\nA video about character consistency.\n",
        "chapters": [["00:00", "Hook"], ["00:30", "Setup"]],
        "tags": [f"tag{i}" for i in range(15)],
        "thumbnail_text": "ONE FACE",
        "thumbnail_prompt": "Constructivist portrait, tungsten 3200K, dutch angle.",
        "promo_tweet": "8 generations. 1 face. {link}",
    }


def test_seo_parses_plain_json(sample_script, monkeypatch):
    monkeypatch.setattr(seo_mod, "seo_llm", lambda: _FakeLLM(json.dumps(_payload())))
    pkg = seo_mod.run_seo(sample_script)
    assert isinstance(pkg, SEOPackage)
    assert len(pkg.chapters) == 2 and pkg.chapters[0] == ("00:00", "Hook")


def test_seo_parses_fenced_json(sample_script, monkeypatch):
    fenced = "```json\n" + json.dumps(_payload()) + "\n```"
    monkeypatch.setattr(seo_mod, "seo_llm", lambda: _FakeLLM(fenced))
    pkg = seo_mod.run_seo(sample_script)
    assert pkg.thumbnail_text == "ONE FACE"


def test_seo_parses_typed_blocks(sample_script, monkeypatch):
    typed = [SimpleNamespace(text=json.dumps(_payload()))]
    monkeypatch.setattr(seo_mod, "seo_llm", lambda: _FakeLLM(typed))
    pkg = seo_mod.run_seo(sample_script)
    assert pkg.titles[0].startswith("Title")


def test_seo_chapter_dict_form(sample_script, monkeypatch):
    payload = _payload()
    payload["chapters"] = [
        {"timestamp": "00:00", "title": "Hook"},
        {"time": "00:30", "name": "Setup"},
    ]
    monkeypatch.setattr(seo_mod, "seo_llm", lambda: _FakeLLM(json.dumps(payload)))
    pkg = seo_mod.run_seo(sample_script)
    assert pkg.chapters == [("00:00", "Hook"), ("00:30", "Setup")]


def test_seo_raises_on_malformed_json(sample_script, monkeypatch):
    monkeypatch.setattr(seo_mod, "seo_llm", lambda: _FakeLLM("garbage"))
    with pytest.raises(RuntimeError, match="SEO returned non-JSON"):
        seo_mod.run_seo(sample_script)
