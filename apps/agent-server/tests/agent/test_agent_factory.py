from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.agent.agent import make_agent


@pytest.mark.asyncio
async def test_make_agent_reads_registry_and_returns_graph(monkeypatch, tmp_path: Path) -> None:
    registry_path = tmp_path / "current.json"
    registry_path.write_text(
        json.dumps(
            {
                "revision": 1,
                "updatedAt": "2026-06-17T00:00:00Z",
                "providers": [],
                "tools": [],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("OPENDESIGN_TOOL_REGISTRY_PATH", str(registry_path))
    monkeypatch.setenv("OPENDESIGN_MODEL", "openai:gpt-5.4-mini")

    created = {}

    def fake_create_deep_agent(**kwargs):
        created.update(kwargs)
        return {"graph": "fake"}

    monkeypatch.setattr("app.agent.agent.create_deep_agent", fake_create_deep_agent)

    graph = await make_agent({})

    assert graph == {"graph": "fake"}
    assert created["model"] == "openai:gpt-5.4-mini"
    assert created["tools"] == []
