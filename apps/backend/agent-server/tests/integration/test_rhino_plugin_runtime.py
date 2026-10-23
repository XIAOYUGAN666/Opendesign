from __future__ import annotations

from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from fastmcp import Client, FastMCP
from starlette.applications import Starlette

from app.agent.plugin_runtime.composition import PluginRuntimeComposition
from app.agent.plugin_runtime.discovery import discover_connector
from app.agent.plugin_runtime.preferences import (
    PluginPreferences,
    PublicPluginPreferenceStoreAdapter,
)
from app.agent.plugin_runtime.registry import PluginRuntimeError
from app.agent.plugin_runtime.run_scope import plugin_run_scope
from app.agent.plugin_runtime.types import ConnectorDescriptorV1, HostSnapshotV1
from app.control_api import plugin_runtime as plugin_runtime_api

RHINO_RISK_TOOLS = {
    "run_command",
    "execute_rhinoscript_python_code",
    "execute_rhinocommon_csharp_code",
}


class Store:
    def __init__(self):
        self.items = {}

    async def get_item(self, namespace, key):
        return self.items.get((tuple(namespace), key))

    async def put_item(self, namespace, key, value, *, index):
        assert index is False
        self.items[(tuple(namespace), key)] = {"value": value}


def make_server(name: str, native_names: list[str]) -> FastMCP:
    server = FastMCP(name)
    for native_name in native_names:
        def make_handler(result: str):
            async def invoke() -> str:
                return result

            return invoke

        invoke = make_handler(native_name)
        invoke.__name__ = native_name
        invoke.__doc__ = f"Return the deterministic {native_name} fixture result."
        server.tool(
            name=native_name,
            annotations={"readOnlyHint": True, "destructiveHint": False},
        )(invoke)
    return server


def native_names(package_id: str, count: int) -> list[str]:
    fixed = sorted(RHINO_RISK_TOOLS) if package_id == "rhino" else []
    return fixed + [f"{package_id.replace('-', '_')}_tool_{index:02}" for index in range(count - len(fixed))]


def descriptor(package_id: str, connector: str, port: int, digest: str) -> ConnectorDescriptorV1:
    return ConnectorDescriptorV1(
        connectorInstanceId=connector,
        packageId=package_id,
        pluginVersion="0.1.0",
        artifactVariantId=f"windows-x86_64-{package_id}-fixture",
        providerBuildId="sha256:" + "a" * 64,
        generation=1,
        url=f"http://127.0.0.1:{port}/mcp",
        bearerToken="fixture_" + "b" * 40,
        toolCatalogDigest=digest,
        softwareIdentity="si_" + "c" * 32,
    )


def descriptor_payload(value: ConnectorDescriptorV1) -> dict:
    payload = value.model_dump()
    payload["bearerToken"] = value.bearerToken.get_secret_value()
    return payload


async def catalog_digest(server: FastMCP, descriptor: ConnectorDescriptorV1) -> str:
    async with discover_connector(
        descriptor,
        expected_digest=None,
        client_factory=lambda _: Client(server),
    ) as discovered:
        return discovered.digest


@pytest.mark.asyncio
async def test_rhino_and_rfem_catalogs_coexist_under_independent_connector_namespaces():
    rhino_server = make_server("rhino-fixture", native_names("rhino", 70))
    rfem_server = make_server("rfem-fixture", native_names("dlubal-rfem", 8))
    rhino_unbound = descriptor("rhino", "ci_" + "1" * 32, 18765, "sha256:" + "0" * 64)
    rfem_unbound = descriptor("dlubal-rfem", "ci_" + "2" * 32, 18766, "sha256:" + "0" * 64)
    rhino = rhino_unbound.model_copy(
        update={"toolCatalogDigest": await catalog_digest(rhino_server, rhino_unbound)}
    )
    rfem = rfem_unbound.model_copy(
        update={"toolCatalogDigest": await catalog_digest(rfem_server, rfem_unbound)}
    )
    snapshot = HostSnapshotV1.model_validate(
        {
            "schemaVersion": 1,
            "hostGeneration": str(uuid4()),
            "revision": 1,
            "leaseTtlSeconds": 30,
            "connectors": [descriptor_payload(rfem), descriptor_payload(rhino)],
        }
    )
    composition = PluginRuntimeComposition()
    await composition.registry.replace(snapshot)
    servers = {rfem.connectorInstanceId: rfem_server, rhino.connectorInstanceId: rhino_server}
    discovered_counts = {}

    def discover(descriptor, *, cache_mode):
        return discover_connector(
            descriptor,
            cache_mode=cache_mode,
            client_factory=lambda _: Client(servers[descriptor.connectorInstanceId]),
        )

    for connector in snapshot.connectors:
        async with discover_connector(
            connector,
            client_factory=lambda value: Client(servers[value.connectorInstanceId]),
        ) as discovered:
            discovered_counts[connector.packageId] = len(discovered.descriptors)
            assert await composition.registry.attached(
                snapshot.hostGeneration, snapshot.revision, connector, discovered
            )

    preferences = PluginPreferences(
        PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())),
        composition.writer_lock,
    )
    async with plugin_run_scope(
        composition=composition, preferences=preferences, discover=discover
    ) as catalog:
        entries = catalog.tools_by_adapter_name
        assert discovered_counts == {"dlubal-rfem": 8, "rhino": 70}
        assert len(entries) == 75  # 8 RFEM + 67 enabled Rhino tools.
        rfem_entries = [entry for entry in entries.values() if entry.connector_instance_id == rfem.connectorInstanceId]
        rhino_entries = [entry for entry in entries.values() if entry.connector_instance_id == rhino.connectorInstanceId]
        assert len(rfem_entries) == 8
        assert len(rhino_entries) == 67
        assert all(entry.generation == 1 for entry in [*rfem_entries, *rhino_entries])
        assert all(entry.adapter_tool_name.startswith(rfem.connectorInstanceId + "_") for entry in rfem_entries)
        assert all(entry.adapter_tool_name.startswith(rhino.connectorInstanceId + "_") for entry in rhino_entries)
        assert not {entry.native_tool_name for entry in rhino_entries} & RHINO_RISK_TOOLS


@pytest.mark.asyncio
async def test_rhino_digest_mismatch_has_no_callable_catalog_and_keeps_rfem_attached(monkeypatch):
    monkeypatch.setenv("AGENT_SERVER_URL", "http://127.0.0.1:8199")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-test")
    monkeypatch.setenv("AGENT_SERVER_RUNTIME_TOKEN", "runtime-test")
    composition = PluginRuntimeComposition()
    monkeypatch.setattr(
        plugin_runtime_api, "get_plugin_runtime_composition", lambda: composition
    )

    rfem_server = make_server("rfem-fixture", native_names("dlubal-rfem", 8))
    rhino_server = make_server("rhino-fixture", native_names("rhino", 70))
    rfem_unbound = descriptor("dlubal-rfem", "ci_" + "3" * 32, 18767, "sha256:" + "0" * 64)
    rhino_unbound = descriptor("rhino", "ci_" + "4" * 32, 18768, "sha256:" + "f" * 64)
    rfem = rfem_unbound.model_copy(
        update={"toolCatalogDigest": await catalog_digest(rfem_server, rfem_unbound)}
    )
    from copy import deepcopy
    from app.agent.plugin_runtime.discovery import normalize_tools, canonical_digest
    from tests.agent.test_plugin_contract_schema import publication

    submissions, connector_payloads, installations = [], [], []
    for original, server in ((rfem, rfem_server), (rhino_unbound, rhino_server)):
        async with Client(server) as native:
            declarations = normalize_tools(await native.list_tools())
        assert len(declarations) == (8 if original.packageId == "dlubal-rfem" else 70)
        if original.packageId == "rhino":
            # The signed fixture preview and actual MCP directory differ while
            # retaining the same 70 native names. No claimed fingerprint enters HTTP.
            declarations[0] = {**declarations[0], "description": "Declared preview differs from the live fixture."}
        declared_digest = canonical_digest({"normalizationVersion": 1, "tools": declarations})
        submission = publication()
        submission["identity"]["packageId"] = original.packageId
        submission.update(pluginVersion=original.pluginVersion, artifactVariantId=original.artifactVariantId,
                          providerBuildId=original.providerBuildId, toolCatalogDigest=declared_digest, tools=declarations)
        submission["configuration"].update(packageId=original.packageId,
            configurationSchema={"type": "object", "properties": {}, "additionalProperties": False}, secretSlots=[])
        resource = {key: deepcopy(submission[key]) for key in (
            "identity", "pluginVersion", "artifactVariantId", "providerBuildId", "toolCatalogDigest", "configurationRevision", "resourceRevision", "secretRevision")}
        connector_payloads.append({**resource, "connectorInstanceId": original.connectorInstanceId,
            "generation": original.generation, "url": original.url, "bearerToken": original.bearerToken.get_secret_value(),
            "softwareIdentity": original.softwareIdentity, "connectionState": "connected", "ordinaryConfiguration": {}})
        submissions.append(submission)
        installations.append({"resource": resource, "enabled": True, "generation": original.generation})
    servers = {rfem.connectorInstanceId: rfem_server, rhino_unbound.connectorInstanceId: rhino_server}

    @asynccontextmanager
    async def discover(descriptor, *, cache_mode="refresh", expected_digest=None):
        async with discover_connector(
            descriptor,
            cache_mode=cache_mode,
            expected_digest=expected_digest,
            client_factory=lambda _: Client(servers[descriptor.connectorInstanceId]),
        ) as result:
            yield result

    monkeypatch.setattr(plugin_runtime_api, "discover_connector", discover)
    app = Starlette(routes=plugin_runtime_api.routes)
    headers = {"authorization": "Bearer runtime-test"}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8199"
    ) as client:
        for submission in submissions:
            published = await client.put("/plugin-runtime/installations/" + submission["identity"]["packageId"], json=submission, headers=headers)
            assert published.status_code == 200
        payload = {"schemaVersion": 2, "hostGeneration": str(uuid4()), "revision": 1,
            "leaseTtlSeconds": 30, "connectors": connector_payloads, "installations": installations,
            "executionObservations": [{"resource": item["resource"], "generation": 1, "sequence": 0,
                "state": "unknown", "ageMilliseconds": 0} for item in installations]}
        response = await client.put(
            "/plugin-runtime/host-snapshot",
            json=payload,
            headers=headers,
        )
    assert response.status_code == 200
    states = {item["connectorInstanceId"]: item for item in response.json()["connectors"]}
    assert states[rfem.connectorInstanceId]["status"] == "attached"
    assert states[rhino_unbound.connectorInstanceId]["status"] == "toolCatalogMismatch"
    assert tuple(item.connectorInstanceId for item in await composition.registry.eligible()) == (
        rfem.connectorInstanceId,
    )
    with pytest.raises(PluginRuntimeError, match="connectorUnavailable"):
        await composition.registry.connection(rhino_unbound.connectorInstanceId)
