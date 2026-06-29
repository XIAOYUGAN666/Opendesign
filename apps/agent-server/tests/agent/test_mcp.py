import json
from pathlib import Path

import pytest

from app.agent.params.tools.mcp import McpServerConfigError, read_mcp_server_config


def test_reads_only_official_http_config(tmp_path: Path) -> None:
    path = tmp_path / "mcp.json"
    path.write_text(
        json.dumps(
            {
                "servers": {
                    "dlubal-rfem-mcp_server": {
                        "transport": "http",
                        "url": "http://127.0.0.1:8765/mcp",
                        "enabled": True,
                        "tools": ["dlubal_rfem_health_check"],
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    config = read_mcp_server_config(path)

    assert config == {
        "dlubal-rfem-mcp_server": {
            "transport": "http",
            "url": "http://127.0.0.1:8765/mcp",
        }
    }


def test_rejects_process_fields(tmp_path: Path) -> None:
    path = tmp_path / "mcp.json"
    path.write_text(
        json.dumps(
            {
                "servers": {
                    "bad": {
                        "transport": "http",
                        "url": "http://127.0.0.1:8765/mcp",
                        "command": "uv",
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(McpServerConfigError, match="forbidden"):
        read_mcp_server_config(path)


def test_missing_config_returns_empty_mapping(tmp_path: Path) -> None:
    assert read_mcp_server_config(tmp_path / "missing.json") == {}
