from __future__ import annotations

from typing import Any
from unittest.mock import patch

import pytest

from app.mcp.client import load_mcp_tools


class FakeMcpClient:
    def __init__(self, config: dict[str, dict[str, Any]]) -> None:
        self.provider_id = next(iter(config))

    async def __aenter__(self) -> "FakeMcpClient":
        if self.provider_id == "bad":
            raise RuntimeError("provider unavailable")
        return self

    async def __aexit__(self, exc_type: object, exc: object, traceback: object) -> None:
        return None

    async def get_tools(self) -> list[str]:
        return [f"{self.provider_id}.tool"]


@pytest.mark.asyncio
async def test_load_mcp_tools_keeps_successful_providers_when_one_fails() -> None:
    config = {
        "bad": {"transport": "http", "url": "http://127.0.0.1:1/mcp"},
        "good": {"transport": "http", "url": "http://127.0.0.1:2/mcp"},
    }

    with patch("langchain_mcp_adapters.client.MultiServerMCPClient", FakeMcpClient):
        tools, failures = await load_mcp_tools(config)

    assert tools == ["good.tool"]
    assert len(failures) == 1
    assert failures[0].provider_id == "bad"
    assert "provider unavailable" in failures[0].error
