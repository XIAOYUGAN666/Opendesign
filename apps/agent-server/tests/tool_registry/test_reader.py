from __future__ import annotations

import json
from pathlib import Path

from app.tool_registry.reader import read_tool_registry


def test_read_richer_tool_registry_snapshot(tmp_path: Path) -> None:
    snapshot = {
        "revision": 7,
        "updatedAt": "2026-06-21T00:00:00Z",
        "providers": [
            {
                "id": "dlubal-rfem-mcp_server",
                "name": "Dlubal RFEM",
                "kind": "mcp",
                "status": "running",
                "endpoint": "http://127.0.0.1:8765/mcp",
                "version": "0.2.0",
                "description": "RFEM provider",
                "sessionMode": "stateful",
                "reloadPolicy": "dynamic_filter",
                "ui": {"icon": "plug", "order": 30, "group": "mcp"},
            }
        ],
        "tools": [
            {
                "name": "dlubal_rfem_get_active_model_info",
                "displayName": "读取当前模型",
                "provider": "dlubal-rfem-mcp_server",
                "kind": "mcp",
                "category": "read",
                "risk": "read",
                "enabled": True,
                "description": "Read active RFEM model metadata.",
                "source": "manifest",
                "domain": "rfem",
                "capability": "read",
                "origin": "manifest",
                "execution": "mcp",
                "requirements": {"env": ["DLUBAL_RFEM_PATH"]},
                "ui": {"icon": "box", "order": 10, "placement": "mcp_menu", "group": "rfem"},
                "interrupt": {"required": False},
            }
        ],
    }
    path = tmp_path / "current.json"
    path.write_text(json.dumps(snapshot), encoding="utf-8")

    registry = read_tool_registry(path)

    assert registry.revision == 7
    assert registry.providers[0].id == "dlubal-rfem-mcp_server"
    assert registry.providers[0].name == "Dlubal RFEM"
    assert registry.providers[0].session_mode == "stateful"
    assert registry.providers[0].reload_policy == "dynamic_filter"
    assert registry.providers[0].ui.icon == "plug"
    assert registry.providers[0].ui.order == 30
    assert registry.providers[0].ui.group == "mcp"
    assert registry.tools[0].displayName == "读取当前模型"
    assert registry.tools[0].source == "manifest"
    assert registry.tools[0].domain == "rfem"
    assert registry.tools[0].capability == "read"
    assert registry.tools[0].origin == "manifest"
    assert registry.tools[0].execution == "mcp"
    assert registry.tools[0].requirements.env == ("DLUBAL_RFEM_PATH",)
    assert registry.tools[0].ui.placement == "mcp_menu"
