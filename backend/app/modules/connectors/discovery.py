from __future__ import annotations

from datetime import timedelta
from ipaddress import ip_address
from typing import Any
from urllib.parse import urlparse

import httpx
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient
from mcp.shared._httpx_utils import MCP_DEFAULT_SSE_READ_TIMEOUT, MCP_DEFAULT_TIMEOUT

from app.modules.connectors.manifest import canonical_capability_name
from app.modules.connectors.models import CapabilityDescriptor, ConnectorManifest


def _is_loopback_url(url: Any) -> bool:
    hostname = urlparse(str(url or "")).hostname
    if not hostname:
        return False
    if hostname.lower() == "localhost":
        return True
    try:
        return ip_address(hostname).is_loopback
    except ValueError:
        return False


def _create_loopback_mcp_http_client(
    headers: dict[str, str] | None = None,
    timeout: httpx.Timeout | None = None,
    auth: httpx.Auth | None = None,
) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        auth=auth,
        follow_redirects=True,
        headers=headers,
        timeout=timeout or httpx.Timeout(MCP_DEFAULT_TIMEOUT, read=MCP_DEFAULT_SSE_READ_TIMEOUT),
        trust_env=False,
    )


def mcp_client_connection_config(client_config: dict[str, Any]) -> dict[str, Any]:
    config = dict(client_config)
    timeout_seconds = config.pop("timeout_seconds", None)
    if timeout_seconds is not None and "timeout" not in config:
        config["timeout"] = timedelta(seconds=int(timeout_seconds))
    if (
        config.get("transport") in {"streamable_http", "streamable-http", "http"}
        and "httpx_client_factory" not in config
        and _is_loopback_url(config.get("url"))
    ):
        config["httpx_client_factory"] = _create_loopback_mcp_http_client
    return config


def _tool_input_schema(tool: BaseTool) -> dict[str, Any]:
    args_schema = getattr(tool, "args_schema", None)
    if args_schema is None:
        return {}
    if isinstance(args_schema, dict):
        return dict(args_schema)
    model_json_schema = getattr(args_schema, "model_json_schema", None)
    if callable(model_json_schema):
        return dict(model_json_schema())
    schema = getattr(args_schema, "schema", None)
    if callable(schema):
        return dict(schema())
    return {}


async def discover_http_capabilities(
    manifest: ConnectorManifest,
    client_config: dict[str, Any],
) -> list[CapabilityDescriptor]:
    client = MultiServerMCPClient({manifest.id: mcp_client_connection_config(client_config)})
    tools = await client.get_tools(server_name=manifest.id)
    descriptors: list[CapabilityDescriptor] = []
    for tool in tools:
        if not isinstance(tool, BaseTool):
            continue
        name = str(getattr(tool, "name", "") or "")
        if not name:
            continue
        metadata = dict(getattr(tool, "metadata", None) or {})
        descriptors.append(
            CapabilityDescriptor(
                type="tool",
                connector_id=manifest.id,
                name=name,
                canonical_name=canonical_capability_name(manifest.id, name),
                description=str(getattr(tool, "description", "") or ""),
                input_schema=_tool_input_schema(tool),
                annotations=metadata,
                display={},
            )
        )
    return descriptors
