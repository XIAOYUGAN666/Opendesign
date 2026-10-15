from __future__ import annotations

import asyncio
import json

import httpx2
from jsonschema_rs import validator_for
from langgraph.errors import GraphInterrupt

from app.agent.plugin_runtime.discovery import discover_connector
from app.agent.plugin_runtime.registry import PluginRegistry, PluginRuntimeError
from app.agent.plugin_runtime.types import (
    ConnectorDescriptorV2,
    DiagnosticResponseV2,
    RFEMDiagnosticV2,
    _deny_schema_retrieval,
)


def classify_diagnostic_failure(error: Exception) -> tuple[str, str]:
    """Project safe typed owner errors; opaque peer text is never authority."""
    if isinstance(error, PluginRuntimeError) and error.category in {
        "authenticationFailed", "authorizationRestricted", "quotaRestricted",
        "apiAccessRestricted", "softwareUnavailable", "unsupportedSoftwareVersion",
    }:
        return error.category, error.category
    if isinstance(error, httpx2.ConnectError):
        return "storedUnverified", "transportUnavailable"
    return "storedUnverified", "resultUnknown"


async def diagnose_application_info(
    registry: PluginRegistry,
    descriptor: ConnectorDescriptorV2,
    request: RFEMDiagnosticV2,
    *,
    revision: int,
    discover=discover_connector,
) -> DiagnosticResponseV2:
    if (
        request.expectedGeneration != descriptor.generation
        or request.expectedRevision != revision
        or request.expectedSecretRevision != descriptor.secretRevision
        or request.expectedResourceRevision != descriptor.resourceRevision
    ):
        raise PluginRuntimeError("staleRevision")
    if descriptor.identity.packageId != "dlubal-rfem":
        raise PluginRuntimeError("diagnosticUnavailable")
    if descriptor.connectionState == "missingSecret" or descriptor.secretRevision == 0:
        raise PluginRuntimeError("credentialMissing")

    def result(status="storedUnverified", failure="resultUnknown"):
        return DiagnosticResponseV2(
            operationId=request.operationId, generation=descriptor.generation,
            revision=revision, secretRevision=descriptor.secretRevision,
            resourceRevision=descriptor.resourceRevision, kind="applicationInfo",
            status=status, failureCategory=failure,
        )

    admit = getattr(registry, "admit_verification", None)
    if admit is None:
        # T20 must borrow this fixed read-only operation through Host admission.
        # Stored keys and successful declaration discovery cannot verify a connection.
        return result()
    try:
        async with admit(
            descriptor, operation_id=request.operationId,
        ):
            async with asyncio.timeout(15):
                async with discover(
                    descriptor, expected_digest=descriptor.toolCatalogDigest,
                    cache_mode="refresh",
                ) as discovered:
                    entries = [entry for entry in discovered.catalog.tools_by_adapter_name.values()
                        if entry.native_tool_name == "get_rfem_application_info"]
                    if len(entries) != 1 or entries[0].risk != "read_only":
                        raise PluginRuntimeError("diagnosticUnavailable")
                    entry = entries[0]
                    routes = [route for native, route in discovered.tool_routes
                        if native == entry.native_tool_name]
                    declarations = [item for item in discovered.descriptors
                        if item["name"] == entry.native_tool_name]
                    if len(routes) != 1 or len(declarations) != 1 or discovered.client is None:
                        raise PluginRuntimeError("diagnosticUnavailable")
                    schema = declarations[0].get("outputSchema")
                    if not isinstance(schema, dict):
                        raise PluginRuntimeError("diagnosticUnavailable")
                    # The ordinary engineering tools keep the official LangChain
                    # converter. This fixed read borrows the same public client so
                    # an MCP error retains its typed structured result.
                    message = await discovered.client.call_tool(
                        routes[0], {}, raise_on_error=False,
                    )
                    data = message.structured_content
                    if (not isinstance(data, dict)
                            or len(json.dumps(data, allow_nan=False)) > 65536
                            or not validator_for(schema, retriever=_deny_schema_retrieval).is_valid(data)):
                        raise PluginRuntimeError("resultUnknown")
                    if message.is_error is False and data.get("status") == "ok":
                        version = data.get("version")
                        if not isinstance(version, str) or not 1 <= len(version) <= 40:
                            raise PluginRuntimeError("resultUnknown")
                        outcome = result("connected", None)
                    elif message.is_error is True and data.get("status") == "error":
                        category = data.get("failureCategory")
                        if category not in {
                            "authenticationFailed", "authorizationRestricted", "quotaRestricted",
                            "apiAccessRestricted", "softwareUnavailable", "unsupportedSoftwareVersion",
                        }:
                            raise PluginRuntimeError("resultUnknown")
                        # Expected typed refusal is a completed read, not an
                        # uncertain dispatch. Exit admission normally and still
                        # enforce its lease/revocation checks before returning.
                        outcome = result(category, category)
                    else:
                        raise PluginRuntimeError("resultUnknown")
            # Admission exit also confirms the borrowed operation remained valid.
        return outcome
    except GraphInterrupt:
        raise
    except Exception as error:  # noqa: BLE001 - opaque MCP failures remain unverifiable, never guessed auth.
        return result(*classify_diagnostic_failure(error))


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
