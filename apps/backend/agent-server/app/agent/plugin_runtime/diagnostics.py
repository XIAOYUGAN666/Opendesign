from __future__ import annotations

import asyncio
import json

from app.agent.plugin_runtime.discovery import discover_connector
from app.agent.plugin_runtime.registry import PluginRegistry, PluginRuntimeError


async def diagnose(
    registry: PluginRegistry,
    connector_id: str,
    generation: int,
    revision: int,
    *,
    kind: str = "mcp",
    discover=discover_connector,
) -> dict[str, object]:
    if kind not in {"mcp", "health", "applicationInfo"}:
        raise PluginRuntimeError("invalidRequest")
    descriptor, _ = await registry.connection(
        connector_id, generation=generation, revision=revision
    )
    async with asyncio.timeout(15):
        async with discover(descriptor, cache_mode="refresh") as result:
            async with registry.admit(descriptor):
                if kind == "mcp":
                    return {
                        "schemaVersion": 1,
                        "kind": kind,
                        "status": "connected",
                        "toolCatalogDigest": result.digest,
                    }
                native = {
                    "health": "health_check",
                    "applicationInfo": "get_rfem_application_info",
                }[kind]
                entry = result.catalog.tools_by_adapter_name.get(
                    connector_id + "_" + native
                )
                if descriptor.packageId != "dlubal-rfem" or entry is None:
                    raise PluginRuntimeError("diagnosticUnavailable")
                message = await entry.tool.ainvoke(
                    {
                        "type": "tool_call",
                        "id": "diagnostic",
                        "name": entry.adapter_tool_name,
                        "args": {},
                    }
                )
                if message.status == "error":
                    raise PluginRuntimeError("softwareUnavailable")
                # No raw Provider output, application paths or local identifiers cross the UI route.
                artifact = message.artifact or {}
                structured = (
                    artifact.get("structured_content")
                    if isinstance(artifact, dict)
                    else None
                )
                if kind == "health":
                    if isinstance(structured, dict) and isinstance(
                        structured.get("result"), str
                    ):
                        encoded = structured["result"]
                        try:
                            if len(encoded) > 65536:
                                raise ValueError("invalidDiagnostic")
                            structured = json.loads(encoded)
                        except (ValueError, TypeError):
                            raise PluginRuntimeError("softwareUnavailable") from None
                    if not isinstance(structured, dict) or not isinstance(
                        structured.get("products"), dict
                    ):
                        content = message.content
                        if isinstance(content, list):
                            content = "".join(
                                block.get("text", "")
                                for block in content
                                if isinstance(block, dict)
                                and block.get("type") == "text"
                            )
                        try:
                            if not isinstance(content, str) or len(content) > 65536:
                                raise ValueError("invalidDiagnostic")
                            structured = json.loads(content)
                        except (ValueError, TypeError):
                            raise PluginRuntimeError("softwareUnavailable") from None
                    if not isinstance(structured, dict):
                        raise PluginRuntimeError("softwareUnavailable")
                    products = structured.get("products", {})
                    rfem = (
                        products.get("rfem", {}) if isinstance(products, dict) else {}
                    )
                    if not isinstance(rfem, dict) or rfem.get("running") is not True:
                        raise PluginRuntimeError("softwareUnavailable")
                return {"schemaVersion": 1, "kind": kind, "status": "ready"}
