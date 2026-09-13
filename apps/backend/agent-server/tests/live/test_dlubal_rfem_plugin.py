"""Opt-in live Agent MCPAdapter gate against a self-contained RFEM Provider."""

from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import os
import secrets
import socket
import tempfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from app.agent.plugin_runtime.discovery import discover_connector
from app.agent.plugin_runtime.execution_gate import wrap_plugin_tool
from app.agent.plugin_runtime.preferences import (
    PluginPreferences,
    PublicPluginPreferenceStoreAdapter,
)
from app.agent.plugin_runtime.registry import PluginRegistry, PluginRuntimeError
from app.agent.plugin_runtime.types import ConnectorDescriptorV1, HostSnapshotV1


class Store:
    def __init__(self) -> None:
        self.values: dict[tuple[tuple[str, ...], str], dict[str, Any]] = {}

    async def get_item(self, namespace: tuple[str, ...], key: str):
        return self.values.get((namespace, key))

    async def put_item(
        self,
        namespace: tuple[str, ...],
        key: str,
        value: dict[str, Any],
        *,
        index: bool,
    ) -> None:
        assert index is False
        self.values[(namespace, key)] = {"value": value}


def _canonical(value: object) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _clean_environment() -> dict[str, str]:
    return {
        name: os.environ[name]
        for name in (
            "SystemRoot",
            "WINDIR",
            "TEMP",
            "TMP",
            "USERPROFILE",
            "APPDATA",
            "LOCALAPPDATA",
        )
        if name in os.environ
    }


async def _start_provider(
    artifact_root: Path,
    release: dict[str, Any],
    credential: str,
    *,
    port: int,
    connector: str,
    generation: int,
    token: str,
    database: str,
) -> asyncio.subprocess.Process:
    envelope = {
        "schemaVersion": 1,
        "connectorInstanceId": connector,
        "generation": generation,
        "bind": {"host": "127.0.0.1", "port": port, "path": "/mcp"},
        "bearerToken": token,
        "credential": {"fieldId": "dlubal-api-key", "revision": 1, "value": credential},
        "data": {"executionDatabase": database},
        "software": {"safeIdentity": "si_" + uuid4().hex, "build": "6.14.0013.249"},
        "providerBuildId": release["providerBuildId"],
    }
    process = await asyncio.create_subprocess_exec(
        str(artifact_root / "runtime/python/python.exe"),
        "-I",
        "-s",
        "-B",
        "-m",
        "dlubal_rfem_mcp.managed_bootstrap",
        cwd=artifact_root,
        env=_clean_environment(),
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    assert process.stdin and process.stdout
    process.stdin.write(_canonical(envelope))
    await process.stdin.drain()
    process.stdin.close()
    ready = json.loads(await asyncio.wait_for(process.stdout.readline(), 30))
    assert ready["kind"] == "ready"
    assert ready["connectorInstanceId"] == connector
    assert ready["generation"] == generation
    return process


def _descriptor(
    release: dict[str, Any], connector: str, generation: int, port: int, token: str
) -> ConnectorDescriptorV1:
    return ConnectorDescriptorV1(
        connectorInstanceId=connector,
        packageId=release["packageId"],
        pluginVersion=release["pluginVersion"],
        artifactVariantId=release["artifactVariantId"],
        providerBuildId=release["providerBuildId"],
        generation=generation,
        url=f"http://127.0.0.1:{port}/mcp",
        bearerToken=token,
        toolCatalogDigest=release["toolCatalogDigest"],
        softwareIdentity="si_" + uuid4().hex,
    )


async def _stop(process: asyncio.subprocess.Process) -> bytes:
    if process.returncode is None:
        process.terminate()
    try:
        await asyncio.wait_for(process.wait(), 10)
    except TimeoutError:
        process.kill()
        await process.wait()
    return await process.stderr.read() if process.stderr else b""


def _structured(value: Any) -> dict[str, Any]:
    artifact = getattr(value, "artifact", None)
    if isinstance(artifact, dict) and isinstance(
        artifact.get("structured_content"), dict
    ):
        return artifact["structured_content"]
    if isinstance(value, tuple) and len(value) == 2 and isinstance(value[1], dict):
        return value[1].get("structured_content", value[1])
    raise AssertionError("Agent adapter did not preserve MCP structured content")


async def run_agent_gate(artifact_root: Path, credential: str) -> dict[str, Any]:
    artifact_root = artifact_root.resolve(strict=True)
    release = json.loads((artifact_root / "release.json").read_text("utf-8"))
    preview = json.loads((artifact_root / "tool-preview.json").read_text("utf-8"))
    connector = "ci_" + uuid4().hex
    host_generation = str(uuid4())
    port = _free_port()
    token = secrets.token_urlsafe(48)
    process: asyncio.subprocess.Process | None = None
    model_guid: str | None = None
    model_creation_attempted = False
    marker = "OPENDESIGN_AGENT_RFEM_" + uuid4().hex

    with tempfile.TemporaryDirectory(prefix="agent-rfem-live-") as data_dir:
        database = str(Path(data_dir) / "execution.sqlite3")
        registry = PluginRegistry()
        preferences = PluginPreferences(
            PublicPluginPreferenceStoreAdapter(SimpleNamespace(store=Store())),
            asyncio.Lock(),
        )
        descriptor = _descriptor(release, connector, 1, port, token)
        try:
            process = await _start_provider(
                artifact_root,
                release,
                credential,
                port=port,
                connector=connector,
                generation=1,
                token=token,
                database=database,
            )
            snapshot = HostSnapshotV1(
                schemaVersion=1,
                hostGeneration=host_generation,
                revision=1,
                leaseTtlSeconds=30,
                connectors=[descriptor],
            )
            await registry.replace(snapshot)
            async with discover_connector(
                descriptor, expected_digest=None
            ) as discovered:
                assert len(discovered.catalog.tools_by_adapter_name) == 8
                if discovered.digest != release["toolCatalogDigest"]:
                    expected = {item["name"]: item for item in preview["tools"]}
                    actual = {item["name"]: item for item in discovered.descriptors}
                    drift = {
                        name: sorted(
                            key
                            for key in set(expected[name]) | set(actual[name])
                            if expected[name].get(key) != actual[name].get(key)
                        )
                        for name in sorted(expected)
                    }
                    raise AssertionError(
                        (discovered.digest, release["toolCatalogDigest"], drift)
                    )
                assert await registry.attached(
                    host_generation, 1, descriptor, discovered.catalog
                )

                def wrapped(native: str):
                    entry = next(
                        item
                        for item in discovered.catalog.tools_by_adapter_name.values()
                        if item.native_tool_name == native
                    )
                    return wrap_plugin_tool(
                        entry.tool,
                        descriptor=descriptor,
                        native_name=native,
                        preference_revision=1,
                        registry=registry,
                        preferences=preferences,
                    )

                old_health = wrapped("health_check")
                health = await old_health.ainvoke({})
                assert '"running": true' in str(health).lower()

                rejected_tool = wrapped("calculate_rfem_model")
                rejected = await rejected_tool.ainvoke(
                    {
                        "name": rejected_tool.name,
                        "args": {
                            "model_guid": "00000000-0000-4000-8000-000000000000",
                            "execution_id": str(uuid4()),
                            "context_id": marker,
                        },
                        "id": "agent-live-provider-error",
                        "type": "tool_call",
                    }
                )
                assert rejected.status == "error"

                script_tool = wrapped("run_rfem_script")
                script_args = {
                    "code": f'app.create_model(name="{marker}")\nprint("{marker}")',
                    "execution_id": str(uuid4()),
                    "context_id": marker,
                }
                model_creation_attempted = True
                script = await script_tool.ainvoke(
                    {
                        "name": script_tool.name,
                        "args": script_args,
                        "id": "agent-live-create",
                        "type": "tool_call",
                    }
                )
                body = _structured(script)
                assert body["state"] == "succeeded", body
                assert marker in body["output"]
                model_guid = body["model_guid"]

                cleanup_args = {
                    "code": "app.close_model(save_changes=False)",
                    "model_guid": model_guid,
                    "execution_id": str(uuid4()),
                    "context_id": marker,
                }
                cleanup = await script_tool.ainvoke(
                    {
                        "name": script_tool.name,
                        "args": cleanup_args,
                        "id": "agent-live-cleanup",
                        "type": "tool_call",
                    }
                )
                assert _structured(cleanup)["state"] == "succeeded"
                model_guid = None
                model_creation_attempted = False

            stderr = await _stop(process)
            process = None
            assert credential.encode() not in stderr
            assert token.encode() not in stderr
            with pytest.raises(PluginRuntimeError, match="connectorCallFailed"):
                await old_health.ainvoke({})
            await registry.drain(connector, 1, expected_revision=1)
            with pytest.raises(PluginRuntimeError, match="connectorDraining"):
                await old_health.ainvoke({})

            next_port = _free_port()
            next_token = secrets.token_urlsafe(48)
            next_descriptor = _descriptor(release, connector, 2, next_port, next_token)
            process = await _start_provider(
                artifact_root,
                release,
                credential,
                port=next_port,
                connector=connector,
                generation=2,
                token=next_token,
                database=database,
            )
            await registry.replace(
                HostSnapshotV1(
                    schemaVersion=1,
                    hostGeneration=host_generation,
                    revision=2,
                    leaseTtlSeconds=30,
                    connectors=[next_descriptor],
                )
            )
            with pytest.raises(PluginRuntimeError, match="generationChanged"):
                await old_health.ainvoke({})
            async with discover_connector(next_descriptor) as restarted:
                assert await registry.attached(
                    host_generation, 2, next_descriptor, restarted.catalog
                )
                next_entry = next(
                    item
                    for item in restarted.catalog.tools_by_adapter_name.values()
                    if item.native_tool_name == "health_check"
                )
                next_health = wrap_plugin_tool(
                    next_entry.tool,
                    descriptor=next_descriptor,
                    native_name="health_check",
                    preference_revision=1,
                    registry=registry,
                    preferences=preferences,
                )
                assert '"running": true' in str(await next_health.ainvoke({})).lower()
            stderr = await _stop(process)
            process = None
            assert credential.encode() not in stderr
            assert next_token.encode() not in stderr
            return {
                "adapter": "langchain.mcp.MCPAdapter",
                "discoveredTools": 8,
                "digest": release["toolCatalogDigest"],
                "health": "connected",
                "mutation": "succeeded",
                "cleanup": "succeeded",
                "drainGate": "connectorDraining",
                "providerError": "errorToolMessage",
                "transportLoss": "connectorCallFailed",
                "restartGate": "generationChanged",
            }
        finally:
            if process is not None:
                await _stop(process)
            if model_guid is not None or model_creation_attempted:
                raise AssertionError(
                    "Agent live disposable model may still be open; close the "
                    "OPENDESIGN_AGENT_RFEM model without saving."
                )


@pytest.mark.skipif(
    os.environ.get("DLUBAL_RFEM_AGENT_LIVE") != "1",
    reason="real Agent/RFEM gate is opt-in",
)
def test_real_agent_mcp_adapter_and_execution_gate() -> None:
    root = os.environ.get("DLUBAL_RFEM_ARTIFACT_ROOT")
    if not root:
        pytest.fail("DLUBAL_RFEM_ARTIFACT_ROOT is required")
    credential = getpass.getpass("Dlubal API key: ")
    try:
        print(json.dumps(asyncio.run(run_agent_gate(Path(root), credential))))
    finally:
        credential = ""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact-root", required=True, type=Path)
    args = parser.parse_args()
    credential = getpass.getpass("Dlubal API key: ")
    try:
        evidence = asyncio.run(run_agent_gate(args.artifact_root, credential))
    finally:
        credential = ""
    print(json.dumps(evidence, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
