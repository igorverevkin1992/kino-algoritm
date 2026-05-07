"""Tests for the StyleGuide schema validation in agents/_style.py."""
from __future__ import annotations

import pytest


def test_bundled_style_guide_loads(monkeypatch):
    # Force the bundled copy by clearing any KINO_STYLE_GUIDE override.
    monkeypatch.delenv("KINO_STYLE_GUIDE", raising=False)
    from kino_constructor.agents._style import load_style_guide
    load_style_guide.cache_clear()
    sg = load_style_guide()
    assert sg["vocabulary"]["positive"]
    assert sg["vocabulary"]["negative"]


def test_summary_uses_validated_fields(monkeypatch):
    monkeypatch.delenv("KINO_STYLE_GUIDE", raising=False)
    from kino_constructor.agents._style import load_style_guide, style_guide_summary
    load_style_guide.cache_clear()
    text = style_guide_summary()
    assert "POSITIVE VOCAB" in text
    assert "NEGATIVE VOCAB" in text


def test_missing_vocabulary_raises_clear_error(tmp_path, monkeypatch):
    bad = tmp_path / "bad.yaml"
    bad.write_text("name: incomplete\npalette: {base: ['gray']}\n")
    monkeypatch.setenv("KINO_STYLE_GUIDE", str(bad))
    from kino_constructor.agents import _style
    _style.load_style_guide.cache_clear()
    with pytest.raises(RuntimeError, match="missing required fields"):
        _style.load_style_guide()
    _style.load_style_guide.cache_clear()


def test_non_mapping_yaml_raises(tmp_path, monkeypatch):
    bad = tmp_path / "bad.yaml"
    bad.write_text("- just\n- a\n- list\n")
    monkeypatch.setenv("KINO_STYLE_GUIDE", str(bad))
    from kino_constructor.agents import _style
    _style.load_style_guide.cache_clear()
    with pytest.raises(RuntimeError, match="not a YAML mapping"):
        _style.load_style_guide()
    _style.load_style_guide.cache_clear()


def test_partial_yaml_with_vocabulary_succeeds(tmp_path, monkeypatch):
    """Only `vocabulary` is mandatory — other fields fall back to defaults."""
    minimal = tmp_path / "min.yaml"
    minimal.write_text(
        "vocabulary:\n"
        "  positive: ['chiaroscuro']\n"
        "  negative: ['neon']\n"
    )
    monkeypatch.setenv("KINO_STYLE_GUIDE", str(minimal))
    from kino_constructor.agents import _style
    _style.load_style_guide.cache_clear()
    summary = _style.style_guide_summary()
    assert "chiaroscuro" in summary
    assert "neon" in summary
    _style.load_style_guide.cache_clear()
