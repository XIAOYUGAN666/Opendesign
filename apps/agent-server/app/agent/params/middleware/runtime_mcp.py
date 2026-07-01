from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient

RFEM_MCP_SERVER_NAME = "dlubal_rfem"
RFEM_MCP_ENDPOINT = "http://127.0.0.1:8765/mcp"


def build_rfem_mcp_server_config() -> dict[str, dict[str, str]]:
    return {
        RFEM_MCP_SERVER_NAME: {
            "transport": "http",
            "url": RFEM_MCP_ENDPOINT,
        }
    }


def create_rfem_mcp_client() -> MultiServerMCPClient:
    return MultiServerMCPClient(
        build_rfem_mcp_server_config(),
        tool_name_prefix=False,
    )


def tool_name(tool: object) -> str:
    return str(getattr(tool, "name", ""))


class RuntimeMCPToolsMiddleware(AgentMiddleware):
    def __init__(
        self,
        *,
        client_factory: Callable[[], Any] = create_rfem_mcp_client,
        logger: logging.Logger | None = None,
    ) -> None:
        self.client_factory = client_factory
        self.logger = logger or logging.getLogger(__name__)

    async def discover_tools(self) -> list[BaseTool]:
        client = self.client_factory()
        return list(await client.get_tools())

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        try:
            mcp_tools = await self.discover_tools()
        except Exception as error:
            self.logger.info(
                "RFEM MCP tools unavailable during runtime discovery: %s",
                error,
            )
            return await handler(request)

        existing = {tool_name(tool) for tool in request.tools}
        merged = list(request.tools) + [
            tool for tool in mcp_tools if tool_name(tool) not in existing
        ]
        return await handler(request.override(tools=merged))
