from __future__ import annotations

from datetime import timedelta
from typing import Any

from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient

from app.mcp_runtime.manifest import canonical_capability_name
from app.mcp_runtime.models import CapabilityDescriptor, ConnectorManifest


def mcp_client_connection_config(client_config: dict[str, Any]) -> dict[str, Any]:
    config = dict(client_config)
    timeout_seconds = config.pop("timeout_seconds", None)
    if timeout_seconds is not None and "timeout" not in config:
        config["timeout"] = timedelta(seconds=int(timeout_seconds))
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
