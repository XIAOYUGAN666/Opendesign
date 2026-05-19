from __future__ import annotations

import asyncio
from typing import Any

try:
    from langchain_mcp_adapters.client import MultiServerMCPClient
    from langchain_mcp_adapters.tools import load_mcp_tools
except Exception:  # pragma: no cover - dependency may be absent in minimal test env
    MultiServerMCPClient = None
    load_mcp_tools = None

from app.runtime.agent_runtime import build_mcp_client_servers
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
            return {
                "server": server,
                "tool": tool,
                "status": "ok",
                "tool_source": "mcp_local",
                "data": data,
            }

        server_cfg = self._resolve_server_config(server=server, mcp_servers=mcp_servers)
        retries = int(server_cfg.get("retries", self._retries))
        timeout_seconds = float(server_cfg.get("timeout_seconds", self._timeout_seconds))
        backoff_seconds = float(server_cfg.get("backoff_seconds", 0.2))
        client_servers = self._build_client_servers(mcp_servers)

        last_error: Exception | None = None
        for attempt in range(1, retries + 2):
            try:
                data = await asyncio.wait_for(
                    self._execute_remote(
                        server=server, tool=tool, args=args, mcp_servers=client_servers
                    ),
                    timeout=timeout_seconds,
                )
                return {
                    "server": server,
                    "tool": tool,
                    "status": "ok",
                    "tool_source": "mcp_remote",
                    "data": data,
                }
            except Exception as exc:
                last_error = exc
                if attempt > retries:
                    break
                await asyncio.sleep(backoff_seconds * attempt)

        raise ToolGatewayError(f"工具调用失败 {server}/{tool}: {last_error}")

    async def execute_unified(
        self,
        *,
        server: str,
        tool: str,
        args: dict[str, Any],
        mcp_servers: dict[str, dict[str, Any]],
        trace_id: str | None = None,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        """统一 MCP 本地与远程调用入口，保留基础追踪上下文。"""
        result = await self.execute(server=server, tool=tool, args=args, mcp_servers=mcp_servers)
        if trace_id:
            result["trace_id"] = trace_id
        if run_id:
            result["run_id"] = run_id
        return result

    def _resolve_server_config(
        self,
        *,
        server: str,
        mcp_servers: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        config = mcp_servers.get(server)
        if not isinstance(config, dict):
            raise ToolGatewayError(f"未配置 MCP server: {server}")
        if not bool(config.get("enabled", True)):
            raise ToolGatewayError(f"MCP server 已禁用: {server}")
        return config

    def _build_client_servers(
        self,
        mcp_servers: dict[str, dict[str, Any]],
    ) -> dict[str, dict[str, Any]]:
        return build_mcp_client_servers(mcp_servers)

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
            candidate_names = self._candidate_tool_names(tool)
            target = next((item for item in tools if item.name in candidate_names), None)
            if target is None:
                available = [item.name for item in tools]
                raise ToolGatewayError(f"server={server} 未找到 tool={tool}, 可用: {available}")
            result = await target.ainvoke(args)
            return self._coerce_remote_result(result)

    def _candidate_tool_names(self, tool: str) -> set[str]:
        names = {tool}
        if "-" in tool:
            names.add(tool.replace("-", "_"))
        if "_" in tool:
            names.add(tool.replace("_", "-"))
        return names

    def _coerce_remote_result(self, result: Any) -> dict[str, Any]:
        if isinstance(result, dict):
            return result

        content = getattr(result, "content", None)
        artifact = getattr(result, "artifact", None)
        if content is not None or artifact is not None:
            data: dict[str, Any] = {}
            if content is not None:
                data["content"] = content
            if artifact is not None:
                data["artifact"] = artifact
            return data

        return {"content": str(result)}


TOOL_GATEWAY = ToolGateway()
