from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any

from fastmcp import Client
from fastmcp.client.group import ClientGroup
from langchain.mcp import MCPAdapter, as_langchain_tool
from mcp.types import ToolAnnotations

from app.agent.plugin_runtime.catalog import (
    PluginToolCatalog,
    PluginToolEntry,
    stable_tool_name,
    validate_tool_aliases,
)
from app.agent.plugin_runtime.connections import create_plugin_client
from app.agent.plugin_runtime.registry import PluginRuntimeError
from app.agent.plugin_runtime.types import ConnectorDescriptorV1, ConnectorDescriptorV2


def canonical_digest(value: Any) -> str:
    return (
        "sha256:"
        + hashlib.sha256(
            json.dumps(
                value,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
        ).hexdigest()
    )


def normalize_tools(tools: list[Any]) -> list[dict[str, Any]]:
    fields = (
        "name",
        "title",
        "description",
        "inputSchema",
        "outputSchema",
        "annotations",
        "_meta",
    )
    normalized = []
    for tool in tools:
        value = tool.model_dump(mode="json", by_alias=True, exclude_none=True)
        normalized.append({key: value[key] for key in fields if key in value})
    if len({item["name"] for item in normalized}) != len(normalized):
        raise PluginRuntimeError("capabilityDrift")
    return sorted(normalized, key=lambda item: item["name"])


def classify_risk(metadata: dict[str, Any]) -> str:
    mcp = metadata.get("mcp")
    tool = mcp.get("tool") if isinstance(mcp, dict) else None
    hints = tool.get("annotations") if isinstance(tool, dict) else None
    if not isinstance(hints, dict):
        return "unknown"
    read, destructive = hints.get("read_only_hint"), hints.get("destructive_hint")
    if read is True and destructive is True:
        return "unknown"
    if read is True:
        return "read_only"
    if destructive is True:
        return "destructive"
    if destructive is False:
        return "write"
    return "unknown"


@dataclass(frozen=True)
class DiscoveredConnector:
    catalog: PluginToolCatalog
    digest: str
    descriptors: tuple[dict[str, Any], ...]
    # Borrowed public adapter client; valid only inside this discovery context.
    client: ClientGroup | None = field(default=None, repr=False, compare=False)
    tool_routes: tuple[tuple[str, str], ...] = ()


@asynccontextmanager
async def discover_connector(
    descriptor: ConnectorDescriptorV1 | ConnectorDescriptorV2,
    *,
    cache_mode: str = "use",
    expected_digest: str | None = "descriptor",
    client_factory: Callable[[ConnectorDescriptorV1 | ConnectorDescriptorV2], Client] = create_plugin_client,
):
    # Import only after package facades have loaded; catalog itself has no params dependency.
    from app.agent.params.middleware.approval.types import ToolIdentity, canonical_hash

    if isinstance(descriptor, ConnectorDescriptorV2) and (
        expected_digest is None or expected_digest == "descriptor"
    ):
        raise PluginRuntimeError("missingExpectedCatalogDigest")
    connector_id = descriptor.connectorInstanceId
    async with MCPAdapter(
        ClientGroup({connector_id: client_factory(descriptor)})
    ) as adapter:
        # One public group listing supplies both signed validation and official
        # conversion. A second listing could change metadata/schema in between.
        grouped_tools = await adapter.client.list_tools(cache_mode=cache_mode)
        routed = []
        native_tools = []
        for declared in grouped_tools:
            route = await adapter.client.resolve_tool(declared.name)
            if route.server_name != connector_id:
                raise PluginRuntimeError("capabilityDrift")
            routed.append((declared, route.upstream_name))
            native_tools.append(declared.model_copy(update={"name": route.upstream_name}))
        normalized = normalize_tools(native_tools)
        digest = canonical_digest({"normalizationVersion": 1, "tools": normalized})
        expected = (
            descriptor.toolCatalogDigest
            if expected_digest == "descriptor"
            else expected_digest
        )
        if expected is not None and digest != expected:
            raise PluginRuntimeError("toolCatalogMismatch")
        entries = []
        originals = {item["name"]: item for item in normalized}
        for declared, native in routed:
            tool = await as_langchain_tool(declared, adapter.client)
            metadata = tool.metadata or {}
            annotations = metadata.get("mcp", {}).get("tool", {}).get("annotations")
            wire_annotations = (
                ToolAnnotations.model_validate(annotations).model_dump(
                    by_alias=True, exclude_none=True
                )
                if annotations is not None
                else None
            )
            if (
                tool.args_schema != originals[native]["inputSchema"]
                or tool.description != originals[native].get("description", "")
                or wire_annotations != originals[native].get("annotations")
            ):
                raise PluginRuntimeError("capabilityDrift")
            alias = tool.name
            if isinstance(descriptor, ConnectorDescriptorV2):
                alias = stable_tool_name(descriptor.identity, native)
                metadata = {
                    **metadata,
                    "mcp": {
                        **metadata.get("mcp", {}),
                        "tool": {**originals[native], **metadata.get("mcp", {}).get("tool", {})},
                    },
                }
                tool = tool.model_copy(update={"name": alias, "metadata": metadata})
            entries.append(PluginToolEntry(
                identity=ToolIdentity(connector_id, native),
                adapter_tool_name=alias,
                native_tool_name=native,
                connector_instance_id=connector_id,
                generation=descriptor.generation,
                schema_digest=digest,
                tool=tool,
                metadata=metadata,
                risk=classify_risk(metadata),
                annotation_revision=canonical_hash(
                    {"annotations": originals[native].get("annotations", {})}
                ),
                plugin_identity=descriptor.identity if isinstance(descriptor, ConnectorDescriptorV2) else None,
            ))
        if len(entries) != len(originals):
            raise PluginRuntimeError("capabilityDrift")
        validate_tool_aliases(entries, frozenset())
        yield DiscoveredConnector(
            PluginToolCatalog({entry.adapter_tool_name: entry for entry in entries}),
            digest,
            tuple(normalized),
            adapter.client,
            tuple((native, declared.name) for declared, native in routed),
        )
