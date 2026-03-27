from __future__ import annotations

import asyncio
from typing import Any

try:
    from langchain_mcp_adapters.client import MultiServerMCPClient
    from langchain_mcp_adapters.tools import load_mcp_tools
except Exception:  # pragma: no cover - dependency may be absent in minimal test env
    MultiServerMCPClient = None
    load_mcp_tools = None

from app.tools.mcp_registry import REGISTRY


class ToolGatewayError(RuntimeError):
    pass


class ToolGateway:
    def __init__(self, retries: int = 2, timeout_seconds: float = 20.0) -> None:
        self._retries = retries
        self._timeout_seconds = timeout_seconds

    async def execute(
        self,
        *,
        server: str,
        tool: str,
        args: dict[str, Any],
        mcp_servers: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        local_tool = REGISTRY.resolve_local_tool(server, tool)
        if local_tool is not None:
            data = await local_tool(args)
            return {"server": server, "tool": tool, "status": "ok", "data": data}

        if server not in mcp_servers:
            raise ToolGatewayError(f"未配置 MCP server: {server}")

        last_error: Exception | None = None
        for attempt in range(1, self._retries + 2):
            try:
                data = await asyncio.wait_for(
                    self._execute_remote(server=server, tool=tool, args=args, mcp_servers=mcp_servers),
                    timeout=self._timeout_seconds,
                )
                return {"server": server, "tool": tool, "status": "ok", "data": data}
            except Exception as exc:
                last_error = exc
                if attempt > self._retries:
                    break
                await asyncio.sleep(0.2 * attempt)

        raise ToolGatewayError(f"工具调用失败 {server}/{tool}: {last_error}")

    async def _execute_remote(
        self,
        *,
        server: str,
        tool: str,
        args: dict[str, Any],
        mcp_servers: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        if MultiServerMCPClient is None or load_mcp_tools is None:
            raise ToolGatewayError("langchain-mcp-adapters 未安装，无法执行远程 MCP 工具")

        client = MultiServerMCPClient(mcp_servers)
        async with client.session(server) as session:
            tools = await load_mcp_tools(session)
            target = next((item for item in tools if item.name == tool), None)
            if target is None:
                available = [item.name for item in tools]
                raise ToolGatewayError(f"server={server} 未找到 tool={tool}, 可用: {available}")
            result = await target.ainvoke(args)
            if isinstance(result, dict):
                return result
            return {"content": str(result)}


TOOL_GATEWAY = ToolGateway()
