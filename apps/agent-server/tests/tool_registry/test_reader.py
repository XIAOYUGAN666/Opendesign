from __future__ import annotations

import json
from pathlib import Path

from app.tool_registry.reader import read_tool_registry


def test_read_tool_registry_snapshot(tmp_path: Path) -> None:
    snapshot = {
        "revision": 7,
        "updatedAt": "2026-06-17T00:00:00Z",
        "providers": [
            {
                "id": "dlubal-rfem",
                "kind": "mcp",
                "status": "running",
                "endpoint": "http://127.0.0.1:8765/mcp",
            }
        ],
        "tools": [
            {
                "name": "dlubal_rfem.get_active_model_info",
                "provider": "dlubal-rfem",
                "kind": "mcp",
                "risk": "read",
                "enabled": True,
                "description": "Read active RFEM model metadata.",
                "interrupt": {
                    "required": False,
                    "allowedDecisions": [],
                    "description": "Read-only RFEM model inspection.",
                },
            }
        ],
    }
    path = tmp_path / "current.json"
    path.write_text(json.dumps(snapshot), encoding="utf-8")

    registry = read_tool_registry(path)

    assert registry.revision == 7
    assert registry.providers[0].id == "dlubal-rfem"
    assert registry.tools[0].name == "dlubal_rfem.get_active_model_info"
    assert registry.tools[0].interrupt.required is False
