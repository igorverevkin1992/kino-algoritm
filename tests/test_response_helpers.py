"""Tests for kino_constructor.agents._response."""
from __future__ import annotations

import pytest

from kino_constructor.agents._response import extract_text, parse_json_or_raise


class _FakeTextBlock:
    """Stand-in for langchain-anthropic typed content blocks."""
    def __init__(self, text: str) -> None:
        self.text = text


def test_extract_text_from_str():
    assert extract_text('{"a": 1}') == '{"a": 1}'


def test_extract_text_strips_json_code_fence():
    raw = "```json\n{\"a\": 1}\n```"
    assert extract_text(raw) == '{"a": 1}'


def test_extract_text_strips_bare_code_fence():
    raw = "```\n[1, 2]\n```"
    assert extract_text(raw) == "[1, 2]"


def test_extract_text_concatenates_dict_blocks():
    raw = [{"type": "text", "text": "{\"a\":"}, {"type": "text", "text": " 1}"}]
    assert extract_text(raw) == '{"a": 1}'


def test_extract_text_handles_typed_blocks():
    raw = [_FakeTextBlock('{"a"'), _FakeTextBlock(': 2}')]
    assert extract_text(raw) == '{"a": 2}'


def test_extract_text_mixed_blocks():
    raw = [{"text": "x"}, _FakeTextBlock("y")]
    assert extract_text(raw) == "xy"


def test_parse_json_or_raise_object():
    assert parse_json_or_raise('{"a": 1}', "T") == {"a": 1}


def test_parse_json_or_raise_array():
    assert parse_json_or_raise("[1, 2]", "T") == [1, 2]


def test_parse_json_or_raise_with_fence():
    raw = "```json\n[{\"k\": \"v\"}]\n```"
    assert parse_json_or_raise(raw, "T") == [{"k": "v"}]


def test_parse_json_or_raise_typed_blocks():
    raw = [_FakeTextBlock('{"x":'), _FakeTextBlock(' true}')]
    assert parse_json_or_raise(raw, "T") == {"x": True}


def test_parse_json_or_raise_malformed_raises_runtime():
    with pytest.raises(RuntimeError, match="MyAgent returned non-JSON"):
        parse_json_or_raise("not-json-at-all", "MyAgent")
