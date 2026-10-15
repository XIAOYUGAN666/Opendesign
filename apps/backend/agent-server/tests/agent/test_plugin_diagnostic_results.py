"""Typed diagnostic results through the production loopback MCP transport."""

import asyncio
import socket
from contextlib import asynccontextmanager
from typing import Literal

import pytest
import uvicorn
from app.agent.plugin_runtime.connections import create_plugin_client
from app.agent.plugin_runtime.diagnostics import diagnose_application_info
from app.agent.plugin_runtime.discovery import canonical_digest, normalize_tools
from app.agent.plugin_runtime.publication import derive_publication
from app.agent.plugin_runtime.registry import PluginRegistry, PluginRuntimeError
from app.agent.plugin_runtime.types import (
    HostSnapshotV2,
    InstalledPluginSubmissionV1,
    MaintenanceCompletionV1,
    MaintenanceRequestV1,
)
from fastmcp import FastMCP
from fastmcp.server.middleware import Middleware
from fastmcp.tools import ToolResult
from pydantic import BaseModel, ConfigDict, Field

from tests.agent.test_plugin_contract_schema import publication
from tests.agent.test_plugin_contract_schema import snapshot as host_snapshot
from tests.agent.test_plugin_diagnostics import diagnostic_request
from tests.agent.test_plugin_discovery import v2_descriptor


class Success(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["ok"]
    version: str = Field(min_length=1, max_length=40)


class Failure(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["error"]
    failureCategory: Literal[
        "authenticationFailed",
        "authorizationRestricted",
        "quotaRestricted",
        "apiAccessRestricted",
        "softwareUnavailable",
        "unsupportedSoftwareVersion",
        "resourceBusy",
    ]


@asynccontextmanager
async def diagnostic_peer(data, *, is_error, schema_mode="typed", after_call=None):
    """A synthetic typed peer, not an RFEM implementation or copied contract."""
    server = FastMCP(
        "typed-diagnostic-fixture", dereference_schemas=schema_mode != "external"
    )
    counts = {"list": 0, "call": 0, "write": 0}

    class Count(Middleware):
        async def on_list_tools(self, context, call_next):
            counts["list"] += 1
            tools = await call_next(context)
            return tools

    server.add_middleware(Count())
    schema = {
        "type": "object",
        "oneOf": [Success.model_json_schema(), Failure.model_json_schema()],
    }
    if schema_mode == "absent":
        schema = None
    elif schema_mode == "unbounded":
        schema = {"type": "object"}
    elif schema_mode == "external":
        schema = {
            "type": "object",
            "$ref": "https://invalid.example/secret-contract.json",
        }

    @server.tool(
        output_schema=schema,
        annotations={"readOnlyHint": True, "destructiveHint": False},
    )
    async def get_rfem_application_info() -> ToolResult:
        """Read synthetic application information without an SDK or software."""
        counts["call"] += 1
        if after_call is not None:
            await after_call()
        return ToolResult(structured_content=data, is_error=is_error)

    @server.tool
    def write_rfem_model() -> str:
        """Never perform any engineering operation during verification."""
        counts["write"] += 1
        raise AssertionError("diagnostic dispatched an engineering write")

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        descriptor = v2_descriptor(
            url=f"http://127.0.0.1:{listener.getsockname()[1]}/mcp",
            connectionState="storedUnverified",
        )
        http = uvicorn.Server(
            uvicorn.Config(
                server.http_app(path="/mcp"), log_level="critical", lifespan="on"
            )
        )
        task = asyncio.create_task(http.serve(sockets=[listener]))
        try:
            async with asyncio.timeout(10):
                while not http.started:
                    if task.done():
                        await task
                    await asyncio.sleep(0.01)
            async with create_plugin_client(descriptor) as client:
                declarations = normalize_tools(await client.list_tools())
            if schema_mode == "external":
                assert declarations[0]["outputSchema"]["$ref"].startswith("https://")
            digest = canonical_digest(
                {"normalizationVersion": 1, "tools": declarations}
            )
            descriptor = descriptor.model_copy(update={"toolCatalogDigest": digest})
            counts["list"] = 0
            yield descriptor, declarations, counts
        finally:
            http.should_exit = True
            await asyncio.wait_for(task, 10)


async def admitted_registry(descriptor, declarations, *, clock=None):
    registry = PluginRegistry(**({"clock": clock} if clock else {}))
    raw = publication()
    raw.update(tools=declarations, toolCatalogDigest=descriptor.toolCatalogDigest)
    await registry.publish(
        derive_publication(InstalledPluginSubmissionV1.model_validate(raw))
    )
    payload = host_snapshot()
    payload["connectors"] = [
        {**descriptor.model_dump(), "bearerToken": descriptor.bearerToken}
    ]
    for item in (payload["installations"][0], payload["executionObservations"][0]):
        item["resource"] = registry.resource(descriptor).model_dump()
    await registry.replace(HostSnapshotV2.model_validate(payload))
    await registry.attached(payload["hostGeneration"], 1, descriptor, object())
    request = MaintenanceRequestV1(
        operationId=diagnostic_request().operationId,
        resource=registry.resource(descriptor),
        expectedRevision=1,
        action="verify",
    )
    assert (await registry.begin_maintenance(request)).status == "granted"
    return registry, request, payload


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "category",
    [
        "authenticationFailed",
        "authorizationRestricted",
        "quotaRestricted",
        "apiAccessRestricted",
        "softwareUnavailable",
        "unsupportedSoftwareVersion",
    ],
)
async def test_typed_error_round_trip_is_safe_value_and_settles_without_new_observation(
    category,
):
    async with diagnostic_peer(
        {"status": "error", "failureCategory": category}, is_error=True
    ) as (descriptor, declarations, counts):
        registry, request, _ = await admitted_registry(descriptor, declarations)
        result = await diagnose_application_info(
            registry, descriptor, diagnostic_request(), revision=1
        )
        assert (result.status, result.failureCategory) == (category, category)
        assert counts == {"list": 1, "call": 1, "write": 0}
        assert (
            await registry.finish_maintenance(
                MaintenanceCompletionV1(**request.model_dump(), observed="compensated")
            )
        ).operationId == request.operationId


@pytest.mark.asyncio
@pytest.mark.parametrize("schema_mode", ["typed", "unbounded"])
async def test_success_uses_one_read_and_settles_maintenance(schema_mode):
    async with diagnostic_peer(
        {"status": "ok", "version": "fixture-1"},
        is_error=False,
        schema_mode=schema_mode,
    ) as (descriptor, declarations, counts):
        registry, request, _ = await admitted_registry(descriptor, declarations)
        result = await diagnose_application_info(
            registry, descriptor, diagnostic_request(), revision=1
        )
        assert (result.status, result.failureCategory) == ("connected", None)
        assert counts == {"list": 1, "call": 1, "write": 0}
        await registry.finish_maintenance(
            MaintenanceCompletionV1(**request.model_dump(), observed="compensated")
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "data,is_error,schema_mode",
    [
        ({"status": "error", "failureCategory": "resourceBusy"}, True, "typed"),
        (
            {"status": "error", "failureCategory": "authenticationFailed"},
            False,
            "typed",
        ),
        ({"status": "ok", "version": "fixture-1"}, True, "typed"),
        ({"status": "ok", "version": 123}, False, "typed"),
        (
            {"status": "error", "failureCategory": "secret-token-private-path"},
            True,
            "typed",
        ),
        ({"status": "ok", "version": "fixture-1"}, False, "absent"),
        ({"status": "ok", "version": "fixture-1"}, False, "external"),
    ],
)
async def test_unknown_or_unbound_result_requires_new_observation(
    data, is_error, schema_mode
):
    async with diagnostic_peer(data, is_error=is_error, schema_mode=schema_mode) as (
        descriptor,
        declarations,
        counts,
    ):
        registry, request, _ = await admitted_registry(descriptor, declarations)
        result = await diagnose_application_info(
            registry, descriptor, diagnostic_request(), revision=1
        )
        assert (result.status, result.failureCategory) == (
            "storedUnverified",
            "resultUnknown",
        )
        assert "secret-token-private-path" not in result.model_dump_json()
        assert counts["list"] == 1 and counts["call"] <= 1 and counts["write"] == 0
        with pytest.raises(PluginRuntimeError, match="resourceUnverifiable"):
            await registry.finish_maintenance(
                MaintenanceCompletionV1(**request.model_dump(), observed="compensated")
            )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case",
    [
        "missing-key",
        "stale-secret",
        "stale-resource",
        "stale-generation",
        "stale-revision",
    ],
)
async def test_missing_key_and_stale_inputs_dispatch_nothing(case):
    descriptor = v2_descriptor(connectionState="storedUnverified")
    request = diagnostic_request()
    if case == "missing-key":
        descriptor = descriptor.model_copy(update={"secretRevision": 0})
        request = request.model_copy(update={"expectedSecretRevision": 0})
    else:
        field = {
            "stale-secret": "expectedSecretRevision",
            "stale-resource": "expectedResourceRevision",
            "stale-generation": "expectedGeneration",
            "stale-revision": "expectedRevision",
        }[case]
        request = request.model_copy(update={field: 2})

    def forbidden(*args, **kwargs):
        pytest.fail("rejected input attempted MCP discovery")

    with pytest.raises(
        PluginRuntimeError,
        match="credentialMissing" if case == "missing-key" else "staleRevision",
    ):
        await diagnose_application_info(
            PluginRegistry(), descriptor, request, revision=1, discover=forbidden
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ["expiry", "revocation"])
async def test_admission_exit_cannot_report_connected_after_expiry_or_generation_revocation(
    change,
):
    state = {}
    now = [100.0]

    async def change_owner():
        if change == "expiry":
            now[0] += 31
        else:
            payload = state["payload"]
            payload.update(revision=2, connectors=[])
            await state["registry"].replace(HostSnapshotV2.model_validate(payload))

    async with diagnostic_peer(
        {"status": "ok", "version": "fixture-1"},
        is_error=False,
        after_call=change_owner,
    ) as (descriptor, declarations, counts):
        registry, request, payload = await admitted_registry(
            descriptor, declarations, clock=lambda: now[0]
        )
        state.update(registry=registry, payload=payload)
        result = await diagnose_application_info(
            registry, descriptor, diagnostic_request(), revision=1
        )
        assert (result.status, result.failureCategory) == (
            "storedUnverified",
            "resultUnknown",
        )
        assert counts == {"list": 1, "call": 1, "write": 0}
        assert registry._required_observations[registry.resource_key(request.resource)]


@pytest.mark.asyncio
async def test_public_adapter_client_closes_and_ordinary_converter_remains_available():
    from app.agent.plugin_runtime.discovery import discover_connector
    from langchain_core.tools import BaseTool

    clients = []

    def actual_client(descriptor):
        client = create_plugin_client(descriptor)
        clients.append(client)
        return client

    @asynccontextmanager
    async def tracked_discover(descriptor, **kwargs):
        async with discover_connector(
            descriptor, client_factory=actual_client, **kwargs
        ) as discovered:
            assert all(isinstance(tool, BaseTool) for tool in discovered.catalog.tools)
            assert {
                entry.native_tool_name
                for entry in discovered.catalog.tools_by_adapter_name.values()
            } == {"get_rfem_application_info", "write_rfem_model"}
            yield discovered

    async with diagnostic_peer(
        {"status": "ok", "version": "fixture-1"}, is_error=False
    ) as (descriptor, declarations, counts):
        registry, _, _ = await admitted_registry(descriptor, declarations)
        result = await diagnose_application_info(
            registry,
            descriptor,
            diagnostic_request(),
            revision=1,
            discover=tracked_discover,
        )
        assert result.status == "connected"
        assert counts == {"list": 1, "call": 1, "write": 0}
    assert len(clients) == 1 and not clients[0].is_connected()


@pytest.mark.asyncio
async def test_real_transport_disconnect_never_verifies_or_silently_settles():
    async with diagnostic_peer(
        {"status": "ok", "version": "fixture-1"}, is_error=False
    ) as (descriptor, declarations, counts):
        registry, request, _ = await admitted_registry(descriptor, declarations)
    # Peer and its listening socket are closed; production transport really fails.
    result = await diagnose_application_info(
        registry, descriptor, diagnostic_request(), revision=1
    )
    assert (result.status, result.failureCategory) == (
        "storedUnverified",
        "resultUnknown",
    )
    assert counts == {"list": 0, "call": 0, "write": 0}
    with pytest.raises(PluginRuntimeError, match="resourceUnverifiable"):
        await registry.finish_maintenance(
            MaintenanceCompletionV1(**request.model_dump(), observed="compensated")
        )
