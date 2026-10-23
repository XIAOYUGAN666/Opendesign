from __future__ import annotations

import asyncio
import json
import socket
import sys
from contextlib import AsyncExitStack
from pathlib import Path
from uuid import uuid4

import pytest

from app.agent.plugin_runtime.connections import create_plugin_client
from app.agent.plugin_runtime.discovery import discover_connector
from app.agent.plugin_runtime.types import ConnectorDescriptorV1


def free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


async def start_probe(name: str, token: str, port: int):
    script = Path(__file__).parents[1] / "fixtures/plugin_mcp_probe.py"
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-I",
        "-s",
        str(script),
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.PIPE,
    )
    assert process.stdin
    process.stdin.write(json.dumps({"name": name, "token": token, "port": port}).encode())
    await process.stdin.drain()
    process.stdin.close()
    for _ in range(100):
        try:
            _reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.close()
            await writer.wait_closed()
            return process
        except OSError:
            if process.returncode is not None:
                break
            await asyncio.sleep(0.05)
    stderr = await process.stderr.read() if process.stderr else b""
    raise AssertionError(f"probe failed to start: {stderr[-400:]!r}")


def descriptor(connector: str, generation: int, port: int, token: str):
    return ConnectorDescriptorV1(
        connectorInstanceId=connector,
        packageId="dlubal-rfem",
        pluginVersion="0.1.0",
        artifactVariantId="windows-x86_64-rfem-6.14.0013.249-dlubal-api-2.14.13",
        providerBuildId="sha256:" + "a" * 64,
        generation=generation,
        url=f"http://127.0.0.1:{port}/mcp",
        bearerToken=token,
        toolCatalogDigest="sha256:" + "b" * 64,
        softwareIdentity="si_" + uuid4().hex,
    )


@pytest.mark.asyncio
async def test_two_authenticated_processes_namespace_and_isolate_connectors():
    connector_a, connector_b = "ci_" + uuid4().hex, "ci_" + uuid4().hex
    token_a, token_b = uuid4().hex + uuid4().hex, uuid4().hex + uuid4().hex
    port_a, port_b = free_port(), free_port()
    processes = [
        await start_probe("alpha", token_a, port_a),
        await start_probe("beta", token_b, port_b),
    ]
    try:
        first = descriptor(connector_a, 1, port_a, token_a)
        second = descriptor(connector_b, 1, port_b, token_b)
        async with AsyncExitStack() as stack:
            discovered_a = await stack.enter_async_context(
                discover_connector(first, expected_digest=None)
            )
            discovered_b = await stack.enter_async_context(
                discover_connector(second, expected_digest=None)
            )
            tool_a = next(iter(discovered_a.catalog.tools_by_adapter_name.values())).tool
            tool_b = next(iter(discovered_b.catalog.tools_by_adapter_name.values())).tool
            assert tool_a.name == f"{connector_a}_inspect"
            assert tool_b.name == f"{connector_b}_inspect"
            assert "alpha" in str(await tool_a.ainvoke({"value": 1}))
            assert "beta" in str(await tool_b.ainvoke({"value": 2}))

        wrong = second.model_copy(update={"bearerToken": token_a})
        with pytest.raises(Exception):
            async with create_plugin_client(wrong):
                pass
        async with discover_connector(first, expected_digest=None) as healthy:
            tool = next(iter(healthy.catalog.tools_by_adapter_name.values())).tool
            assert "alpha" in str(await tool.ainvoke({"value": 3}))
    finally:
        for process in processes:
            if process.returncode is None:
                process.terminate()
            await asyncio.wait_for(process.wait(), 10)


@pytest.mark.asyncio
async def test_v2_real_process_alias_reconnect_keeps_native_binding_and_frozen_wrapper():
    from contextlib import asynccontextmanager

    from app.agent.plugin_runtime.discovery import canonical_digest, normalize_tools
    from app.agent.plugin_runtime.execution_gate import wrap_plugin_tool
    from app.agent.plugin_runtime.types import ToolPreferenceV2
    from tests.agent.test_plugin_discovery import v2_descriptor

    class RestrictedAdmission:
        @asynccontextmanager
        async def admit_scope(self, descriptor, *, scope_ref):
            assert scope_ref == "process-fixture"
            yield

    aliases = []
    for generation in (1, 2):
        port, token = free_port(), uuid4().hex + uuid4().hex
        process = await start_probe("stable", token, port)
        try:
            candidate = v2_descriptor(generation=generation, url=f"http://127.0.0.1:{port}/mcp", bearerToken=token)
            async with create_plugin_client(candidate) as client:
                digest = canonical_digest({"normalizationVersion": 1, "tools": normalize_tools(await client.list_tools())})
            candidate = candidate.model_copy(update={"toolCatalogDigest": digest})
            async with discover_connector(candidate, expected_digest=digest) as discovered:
                tool = discovered.catalog.tools[0]
                aliases.append(tool.name)
                wrapped = wrap_plugin_tool(tool, descriptor=candidate, native_name="inspect",
                    frozen_selection=ToolPreferenceV2(nativeToolName="inspect", permission="ask", semanticFingerprint="sha256:" + "a" * 64),
                    scope_ref="process-fixture", registry=RestrictedAdmission())
                assert "stable" in str(await wrapped.ainvoke({"value": generation}))
                assert wrapped.args_schema == tool.args_schema
                assert wrapped.metadata == tool.metadata
        finally:
            if process.returncode is None:
                process.terminate()
            await asyncio.wait_for(process.wait(), 10)
    assert aliases == ["dlubal_rfem__inspect", "dlubal_rfem__inspect"]
