from __future__ import annotations

import re

from langchain_core.tools import BaseTool

MCP_CONNECT_TOOL_NAME = "mcp_connect"
MCP_LIST_SERVERS_TOOL_NAME = "mcp_list_servers"
MCP_TOOL_NAME_PREFIX = "mcp__"
MCP_ENABLED_SERVERS_STATE_KEY = "mcp_enabled_servers"

_MCP_SAFE_NAME_RE = re.compile(r"[^a-zA-Z0-9_-]+")


def normalize_mcp_name(name: str, *, fallback: str = "tool") -> str:
    normalized = _MCP_SAFE_NAME_RE.sub("_", str(name or "").strip()).strip("_").lower()
    return normalized or fallback


def build_mcp_tool_name(server_name: str, tool_name: str) -> str:
    return (
        f"{MCP_TOOL_NAME_PREFIX}"
        f"{normalize_mcp_name(server_name, fallback='server')}__"
        f"{normalize_mcp_name(tool_name, fallback='tool')}"
    )


def parse_mcp_tool_name(name: str) -> tuple[str, str] | None:
    text = str(name or "")
    if not text.startswith(MCP_TOOL_NAME_PREFIX):
        return None
    parts = text.split("__", 2)
    if len(parts) != 3 or not parts[1] or not parts[2]:
        return None
    return parts[1], parts[2]


def is_mcp_tool_name(name: str) -> bool:
    return parse_mcp_tool_name(name) is not None


def canonicalize_mcp_tool(tool: BaseTool, server_name: str) -> BaseTool:
    raw_tool_name = str(getattr(tool, "name", "") or "")
    metadata = dict(getattr(tool, "metadata", None) or {})
    metadata["mcp_server"] = server_name
    metadata["connector_id"] = server_name
    metadata["mcp_tool_name"] = raw_tool_name
    canonical_name = build_mcp_tool_name(server_name, raw_tool_name)
    metadata["canonical_name"] = canonical_name

    if hasattr(tool, "model_copy"):
        copied = tool.model_copy(
            update={
                "name": canonical_name,
                "metadata": metadata,
            }
        )
        if isinstance(copied, BaseTool):
            return copied

    setattr(tool, "name", canonical_name)
    setattr(tool, "metadata", metadata)
    return tool
