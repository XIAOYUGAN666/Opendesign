import json
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest
from langchain_core.messages import ToolMessage

from app.agent.plugin_runtime.catalog import PluginToolCatalog
from app.agent.plugin_runtime.diagnostics import diagnose
from app.agent.plugin_runtime.registry import PluginRegistry, PluginRuntimeError
from tests.agent.test_plugin_registry import snapshot


@pytest.mark.asyncio
@pytest.mark.parametrize("running", [True, False])
async def test_health_reads_official_text_result_without_exposing_raw_output(running):
    initial = snapshot()
    descriptor = initial.connectors[0]
    registry = PluginRegistry()
    await registry.replace(initial)
    calls = []

    class Tool:
        async def ainvoke(self, request):
            calls.append(request)
            return ToolMessage(tool_call_id="diagnostic", content=json.dumps({
                "products": {"rfem": {"running": running}}, "privatePath": "C:/private/user",
            }))

    name = descriptor.connectorInstanceId + "_health_check"
    entry = SimpleNamespace(tool=Tool(), adapter_tool_name=name, risk="unknown")
    discovered = SimpleNamespace(catalog=PluginToolCatalog({name: entry}), digest=descriptor.toolCatalogDigest)
    await registry.attached(initial.hostGeneration, 1, descriptor, discovered)

    @asynccontextmanager
    async def discover(*args, **kwargs):
        yield discovered

    if running:
        result = await diagnose(registry, descriptor.connectorInstanceId, 1, 1, kind="health", discover=discover)
        assert result == {"schemaVersion": 1, "kind": "health", "status": "ready"}
    else:
        with pytest.raises(PluginRuntimeError, match="softwareUnavailable"):
            await diagnose(registry, descriptor.connectorInstanceId, 1, 1, kind="health", discover=discover)
    assert len(calls) == 1 and calls[0]["args"] == {}


@pytest.mark.asyncio
async def test_health_reads_fastmcp_string_structured_result():
    initial = snapshot()
    descriptor = initial.connectors[0]
    registry = PluginRegistry()
    await registry.replace(initial)

    class Tool:
        async def ainvoke(self, request):
            return ToolMessage(
                tool_call_id="diagnostic",
                content=json.dumps({"products": {"rfem": {"running": True}}}),
                artifact={
                    "structured_content": {
                        "result": json.dumps(
                            {"products": {"rfem": {"running": True}}}
                        )
                    }
                },
            )

    name = descriptor.connectorInstanceId + "_health_check"
    entry = SimpleNamespace(tool=Tool(), adapter_tool_name=name, risk="unknown")
    discovered = SimpleNamespace(
        catalog=PluginToolCatalog({name: entry}),
        digest=descriptor.toolCatalogDigest,
    )
    await registry.attached(initial.hostGeneration, 1, descriptor, discovered)

    @asynccontextmanager
    async def discover(*args, **kwargs):
        yield discovered

    assert await diagnose(
        registry,
        descriptor.connectorInstanceId,
        1,
        1,
        kind="health",
        discover=discover,
    ) == {"schemaVersion": 1, "kind": "health", "status": "ready"}


def diagnostic_request():
    from app.agent.plugin_runtime.types import RFEMDiagnosticV2

    return RFEMDiagnosticV2(operationId="00000000-0000-0000-0000-000000000018",
        expectedGeneration=1, expectedRevision=1, expectedSecretRevision=1,
        expectedResourceRevision=1, kind="applicationInfo")


@pytest.mark.asyncio
@pytest.mark.parametrize("ready", [True, False])
async def test_read_only_diagnostic_validates_actual_public_mcp_response_without_writes(ready):
    from fastmcp import Client, FastMCP

    from app.agent.plugin_runtime import diagnostics
    from app.agent.plugin_runtime.discovery import (
        canonical_digest,
        discover_connector,
        normalize_tools,
    )
    from tests.agent.test_plugin_discovery import v2_descriptor

    primitive = getattr(diagnostics, "diagnose_application_info", None)
    assert callable(primitive), "fixed read-only V2 diagnostic primitive missing"
    server = FastMCP("diagnostic")
    calls = []

    @server.tool(annotations={"readOnlyHint": True})
    def get_rfem_application_info() -> dict:
        """Read safe application version through the authenticated fixture."""
        calls.append("read")
        if not ready:
            raise RuntimeError("opaque authentication or quota or build detail")
        return {"status": "ok", "version": "6.14.0013"}

    @server.tool
    def write_rfem_model() -> str:
        """A write must never be dispatched by diagnostics."""
        pytest.fail("diagnostic attempted an engineering write")

    async with Client(server) as client:
        digest = canonical_digest({"normalizationVersion": 1, "tools": normalize_tools(await client.list_tools())})
    descriptor = v2_descriptor(connectionState="storedUnverified", toolCatalogDigest=digest)

    class RestrictedDiagnosticAdmission:
        @asynccontextmanager
        async def admit_verification(self, actual, *, operation_id):
            assert actual == descriptor and operation_id == diagnostic_request().operationId
            yield

    @asynccontextmanager
    async def discover(actual, **kwargs):
        async with discover_connector(actual, client_factory=lambda _: Client(server), **kwargs) as result:
            yield result

    result = await primitive(RestrictedDiagnosticAdmission(), descriptor, diagnostic_request(), revision=1, discover=discover)
    assert result.status == ("connected" if ready else "storedUnverified")
    assert result.failureCategory == (None if ready else "resultUnknown")
    assert result.secretRevision == result.resourceRevision == 1
    assert calls == ["read"]
    assert "opaque" not in result.model_dump_json()


@pytest.mark.asyncio
async def test_diagnostic_without_host_operation_admission_is_unverifiable_and_zero_dispatch():
    from app.agent.plugin_runtime import diagnostics
    from tests.agent.test_plugin_discovery import v2_descriptor

    primitive = getattr(diagnostics, "diagnose_application_info", None)
    assert callable(primitive), "fixed read-only V2 diagnostic primitive missing"

    def forbidden(*_args, **_kwargs):
        pytest.fail("unsupported Host role must not reach MCP")

    result = await primitive(PluginRegistry(), v2_descriptor(connectionState="storedUnverified"), diagnostic_request(), revision=1, discover=forbidden)
    assert result.status == "storedUnverified" and result.failureCategory == "resultUnknown"


@pytest.mark.asyncio
@pytest.mark.parametrize("response_kind", ["error", "malformed"])
async def test_actual_mcp_unknown_result_requires_new_idle_before_maintenance_completion(
    response_kind,
):
    from app.agent.plugin_runtime.diagnostics import diagnose_application_info
    from app.agent.plugin_runtime.discovery import (
        canonical_digest,
        discover_connector,
        normalize_tools,
    )
    from app.agent.plugin_runtime.publication import derive_publication
    from app.agent.plugin_runtime.types import (
        HostSnapshotV2,
        InstalledPluginSubmissionV1,
        MaintenanceCompletionV1,
        MaintenanceRequestV1,
    )
    from fastmcp import Client, FastMCP

    from tests.agent.test_plugin_contract_schema import publication
    from tests.agent.test_plugin_contract_schema import snapshot as v2_snapshot
    from tests.agent.test_plugin_discovery import v2_descriptor

    server = FastMCP("unknown-diagnostic-result")
    calls = []

    @server.tool(annotations={"readOnlyHint": True})
    def get_rfem_application_info() -> dict:
        """Read a synthetic application response without engineering writes."""
        calls.append("read")
        if response_kind == "error":
            raise RuntimeError("opaque Provider failure")
        return {"status": "ok", "version": 123}

    async with Client(server) as client:
        declarations = normalize_tools(await client.list_tools())
    digest = canonical_digest({"normalizationVersion": 1, "tools": declarations})
    raw = publication()
    raw.update(tools=declarations, toolCatalogDigest=digest)
    registry = PluginRegistry()
    await registry.publish(
        derive_publication(InstalledPluginSubmissionV1.model_validate(raw))
    )
    descriptor = v2_descriptor(
        toolCatalogDigest=digest, connectionState="storedUnverified"
    )
    payload = v2_snapshot()
    payload["connectors"] = [
        {**descriptor.model_dump(), "bearerToken": descriptor.bearerToken}
    ]
    payload["installations"][0]["resource"] = registry.resource(descriptor).model_dump()
    payload["executionObservations"][0]["resource"] = registry.resource(
        descriptor
    ).model_dump()
    initial = HostSnapshotV2.model_validate(payload)
    await registry.replace(initial)
    await registry.attached(initial.hostGeneration, 1, descriptor, object())
    diagnostic = diagnostic_request()
    request = MaintenanceRequestV1(
        operationId=diagnostic.operationId,
        resource=registry.resource(descriptor),
        expectedRevision=1,
        action="verify",
    )
    assert (await registry.begin_maintenance(request)).status == "granted"

    @asynccontextmanager
    async def discover(actual, **kwargs):
        async with discover_connector(
            actual, client_factory=lambda _: Client(server), **kwargs
        ) as discovered:
            yield discovered

    result = await diagnose_application_info(
        registry, descriptor, diagnostic, revision=1, discover=discover
    )
    assert (
        result.status == "storedUnverified"
        and result.failureCategory == "resultUnknown"
    )
    assert "opaque" not in result.model_dump_json()
    assert calls == ["read"]
    completion = MaintenanceCompletionV1(**request.model_dump(), observed="compensated")
    with pytest.raises(PluginRuntimeError, match="resourceUnverifiable"):
        await registry.finish_maintenance(completion)
    payload["revision"] = 2
    payload["executionObservations"][0]["sequence"] = 2
    await registry.replace(HostSnapshotV2.model_validate(payload))
    assert (
        await registry.finish_maintenance(completion)
    ).operationId == request.operationId


@pytest.mark.asyncio
@pytest.mark.parametrize("observed", ["repairRequired", "pendingActivation"])
async def test_first_prepare_incomplete_completion_blocks_new_actual_resource(observed):
    from app.agent.plugin_runtime.discovery import (
        canonical_digest,
        discover_connector,
        normalize_tools,
    )
    from app.agent.plugin_runtime.publication import derive_publication
    from app.agent.plugin_runtime.types import (
        HostSnapshotV2,
        InstalledPluginSubmissionV1,
        MaintenanceCompletionV1,
        MaintenanceRequestV1,
    )
    from fastmcp import Client, FastMCP

    from tests.agent.test_plugin_contract_schema import publication
    from tests.agent.test_plugin_contract_schema import snapshot as v2_snapshot
    from tests.agent.test_plugin_discovery import v2_descriptor

    server = FastMCP("incomplete-first-prepare")

    @server.tool(annotations={"readOnlyHint": True})
    def get_rfem_application_info() -> dict:
        """Return safe fixture metadata without any engineering operation."""
        return {"status": "ok", "version": "fixture"}

    async with Client(server) as client:
        declarations = normalize_tools(await client.list_tools())
    digest = canonical_digest({"normalizationVersion": 1, "tools": declarations})
    raw = publication()
    raw.update(
        tools=declarations,
        toolCatalogDigest=digest,
        secretRevision=0,
        configurationRevision=0,
        resourceRevision=0,
    )
    raw["configuration"].update(
        revision=0,
        effectiveResourceRevision=0,
        secretSlots=[],
        configurationSchema={
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    )
    registry = PluginRegistry()
    original = derive_publication(InstalledPluginSubmissionV1.model_validate(raw))
    await registry.publish(original)
    old_resource = registry.resource(original)
    payload = v2_snapshot()
    payload.update(
        connectors=[],
        executionObservations=[],
        installations=[
            {"resource": old_resource.model_dump(), "enabled": True, "generation": 0}
        ],
    )
    initial = HostSnapshotV2.model_validate(payload)
    await registry.replace(initial)
    request = MaintenanceRequestV1(
        operationId=diagnostic_request().operationId,
        resource=old_resource,
        expectedRevision=1,
        action="configure",
    )
    assert (await registry.begin_maintenance(request)).status == "granted"
    raw.update(configurationRevision=1, resourceRevision=1)
    raw["configuration"].update(revision=1, effectiveResourceRevision=1)
    await registry.publish(
        derive_publication(InstalledPluginSubmissionV1.model_validate(raw))
    )
    descriptor = v2_descriptor(toolCatalogDigest=digest, secretRevision=0)
    payload = v2_snapshot()
    payload.update(
        revision=2,
        connectors=[{**descriptor.model_dump(), "bearerToken": descriptor.bearerToken}],
    )
    payload["installations"][0]["resource"] = registry.resource(descriptor).model_dump()
    payload["executionObservations"][0].update(
        resource=registry.resource(descriptor).model_dump(), state="unknown", sequence=0
    )
    current = HostSnapshotV2.model_validate(payload)
    await registry.replace(current)
    async with discover_connector(
        descriptor, client_factory=lambda _: Client(server), expected_digest=digest
    ) as discovered:
        await registry.attached(
            current.hostGeneration, 2, descriptor, discovered.catalog
        )
    assert (
        await registry.finish_maintenance(
            MaintenanceCompletionV1(**request.model_dump(), observed=observed)
        )
    ).resource == old_resource
    preview = await registry.preview(descriptor.identity.packageId)
    plugin = SimpleNamespace(preview=preview, descriptor=descriptor)
    with pytest.raises(PluginRuntimeError, match="resourceNotReady"):
        await registry.pin_inputs(
            "synthetic-thread", "ps_incomplete", current.hostGeneration, 2, [plugin]
        )
    with pytest.raises(PluginRuntimeError, match="resourceNotReady"):
        async with registry.admit(descriptor):
            pytest.fail("incomplete prepared resource admitted engineering dispatch")
    payload["revision"] = 3
    payload["executionObservations"][0].update(state="idle", sequence=2)
    await registry.replace(HostSnapshotV2.model_validate(payload))
    repair = MaintenanceRequestV1(
        operationId="00000000-0000-0000-0000-000000000019",
        resource=registry.resource(descriptor),
        expectedRevision=3,
        action="configure",
    )
    assert (await registry.begin_maintenance(repair)).status == "granted"
    await registry.finish_maintenance(
        MaintenanceCompletionV1(**repair.model_dump(), observed="compensated")
    )
    assert registry.resource_key(old_resource) in registry._blocked_resources
    await registry.pin_inputs(
        "synthetic-thread", "ps_repaired", current.hostGeneration, 3, [plugin]
    )
    await registry.release_scope("ps_repaired")


@pytest.mark.parametrize("category,status", [
    ("authenticationFailed", "authenticationFailed"),
    ("quotaRestricted", "quotaRestricted"),
    ("authorizationRestricted", "authorizationRestricted"),
    ("apiAccessRestricted", "apiAccessRestricted"),
    ("unsupportedSoftwareVersion", "unsupportedSoftwareVersion"),
    ("authentication or quota", "storedUnverified"),
])
def test_auth_and_quota_error_categories_remain_distinct_or_ambiguous(category, status):
    from app.agent.plugin_runtime import diagnostics

    classify = getattr(diagnostics, "classify_diagnostic_failure", None)
    assert callable(classify), "safe typed classification missing"
    state, failure = classify(PluginRuntimeError(category))
    assert state == status
    assert failure == (category if status != "storedUnverified" else "resultUnknown")


@pytest.mark.asyncio
async def test_v2_host_diagnostic_handler_is_registered_ui_denied_and_unsupported_fail_closed(monkeypatch):
    import httpx
    from starlette.applications import Starlette
    from starlette.routing import Route

    from app.control_api import plugin_runtime as api
    from tests.agent.test_plugin_discovery import v2_descriptor

    handler = getattr(api, "diagnostic_v2", None)
    assert callable(handler), "unregistered generated V2 Host diagnostic wiring missing"
    assert handler in {route.endpoint for route in api.routes}
    descriptor = v2_descriptor(connectionState="storedUnverified")

    class ConnectionFixture:
        revision = 1

        async def connection(self, connector_id, *, generation, revision):
            assert connector_id == descriptor.connectorInstanceId and generation == revision == 1
            return descriptor, None

    monkeypatch.setenv("AGENT_SERVER_URL", "http://127.0.0.1:8199")
    monkeypatch.setenv("AGENT_SERVER_RUNTIME_TOKEN", "synthetic-host")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "synthetic-ui")
    monkeypatch.setattr(api, "get_plugin_runtime_composition", lambda: SimpleNamespace(registry=ConnectionFixture()))
    app = Starlette(routes=[Route("/future-diagnostic/{connector_id}", handler, methods=["POST"])])
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://127.0.0.1:8199") as client:
        path = "/future-diagnostic/" + descriptor.connectorInstanceId
        denied = await client.post(path, json=diagnostic_request().model_dump(), headers={"authorization": "Bearer synthetic-ui"})
        assert denied.status_code == 403
        result = await client.post(path, json=diagnostic_request().model_dump(), headers={"authorization": "Bearer synthetic-host"})
        assert result.status_code == 200
        assert result.json()["status"] == "storedUnverified"
        assert result.json()["failureCategory"] == "resultUnknown"
