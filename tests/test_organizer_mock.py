"""Mock-LLM tests for the Organizer agent."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from kino_constructor.agents import organizer as organizer_mod
from kino_constructor.graph.state import AssetManifest


class _FakeLLM:
    def __init__(self, content):
        self._content = content

    def invoke(self, _messages):
        return SimpleNamespace(content=self._content)


def _scan_records(media_folder):
    """Match shape returned by file_organizer.scan_folder."""
    return [
        {
            "original_path": str(p),
            "asset_type": "still" if p.suffix == ".png" else "clip",
            "duration_seconds": None,
            "width": 1920,
            "height": 1080,
        }
        for p in sorted(media_folder.iterdir())
    ]


def _setup_media(tmp_path, count=2):
    media = tmp_path / "media"
    media.mkdir()
    files = []
    for i in range(count):
        f = media / f"raw_{i}.png"
        f.write_bytes(b"\x00")
        files.append(f)
    return media, files


def test_organizer_accepts_assets_envelope(tmp_path, sample_script, monkeypatch):
    media, files = _setup_media(tmp_path, count=2)
    payload = {
        "assets": [
            {"original_path": str(files[0]), "scene_id": "sc01",
             "asset_type": "still", "sequence": 1},
            {"original_path": str(files[1]), "scene_id": "unmapped",
             "asset_type": "still", "sequence": 1},
        ]
    }
    monkeypatch.setattr(organizer_mod, "scan_folder", _scan_records)
    monkeypatch.setattr(organizer_mod, "organizer_llm", lambda: _FakeLLM(json.dumps(payload)))

    manifest = organizer_mod.run_organizer(media, sample_script)

    assert isinstance(manifest, AssetManifest)
    assert len(manifest.assets) == 1
    assert manifest.assets[0].scene_id == "sc01"


def test_organizer_accepts_bare_array(tmp_path, sample_script, monkeypatch):
    media, files = _setup_media(tmp_path, count=1)
    payload = [
        {"original_path": str(files[0]), "scene_id": "sc01",
         "asset_type": "still", "sequence": 1},
    ]
    monkeypatch.setattr(organizer_mod, "scan_folder", _scan_records)
    monkeypatch.setattr(organizer_mod, "organizer_llm", lambda: _FakeLLM(json.dumps(payload)))

    manifest = organizer_mod.run_organizer(media, sample_script)
    assert len(manifest.assets) == 1
    assert manifest.coverage_report["sc01"] is True


def test_organizer_handles_typed_textblock(tmp_path, sample_script, monkeypatch):
    media, files = _setup_media(tmp_path, count=1)
    payload = {"assets": [
        {"original_path": str(files[0]), "scene_id": "sc01",
         "asset_type": "still", "sequence": 1},
    ]}
    typed = [SimpleNamespace(text=json.dumps(payload))]
    monkeypatch.setattr(organizer_mod, "scan_folder", _scan_records)
    monkeypatch.setattr(organizer_mod, "organizer_llm", lambda: _FakeLLM(typed))

    manifest = organizer_mod.run_organizer(media, sample_script)
    assert manifest.assets[0].scene_id == "sc01"


def test_organizer_handles_fenced_json(tmp_path, sample_script, monkeypatch):
    media, files = _setup_media(tmp_path, count=1)
    payload = {"assets": [
        {"original_path": str(files[0]), "scene_id": "sc01",
         "asset_type": "still", "sequence": 1},
    ]}
    fenced = "```json\n" + json.dumps(payload) + "\n```"
    monkeypatch.setattr(organizer_mod, "scan_folder", _scan_records)
    monkeypatch.setattr(organizer_mod, "organizer_llm", lambda: _FakeLLM(fenced))

    manifest = organizer_mod.run_organizer(media, sample_script)
    assert len(manifest.assets) == 1


def test_organizer_raises_on_malformed_json(tmp_path, sample_script, monkeypatch):
    media, _ = _setup_media(tmp_path, count=1)
    monkeypatch.setattr(organizer_mod, "scan_folder", _scan_records)
    monkeypatch.setattr(organizer_mod, "organizer_llm", lambda: _FakeLLM("not json"))

    with pytest.raises(RuntimeError, match="Organizer returned non-JSON"):
        organizer_mod.run_organizer(media, sample_script)


def test_organizer_empty_folder_short_circuits(tmp_path, sample_script, monkeypatch):
    media = tmp_path / "media"
    media.mkdir()
    monkeypatch.setattr(organizer_mod, "scan_folder", lambda _: [])
    # llm should NEVER be called
    monkeypatch.setattr(organizer_mod, "organizer_llm",
                        lambda: pytest.fail("organizer_llm should not be invoked"))

    manifest = organizer_mod.run_organizer(media, sample_script)
    assert manifest.assets == []
    assert set(manifest.missing_scenes) == {s.scene_id for s in sample_script.scenes}
