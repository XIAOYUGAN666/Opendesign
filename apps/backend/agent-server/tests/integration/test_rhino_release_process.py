"""Exercise a built private Provider through the native protocol host and Agent MCPAdapter."""

from __future__ import annotations

import asyncio
import json
import os
import queue
import shutil
import socket
import subprocess
import threading
import uuid
from io import BytesIO
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

import pytest

from app.agent.plugin_runtime.discovery import discover_connector
from app.agent.plugin_runtime.execution_gate import wrap_plugin_tool
from app.agent.plugin_runtime.preferences import (
    PluginPreferences,
    PublicPluginPreferenceStoreAdapter,
    RHINO_DEFAULT_DISABLED_TOOLS,
)
from app.agent.plugin_runtime.registry import PluginRegistry, PluginRuntimeError
from app.agent.plugin_runtime.types import ConnectorDescriptorV1, HostSnapshotV1


WORKSPACE_ROOT = Path(__file__).resolve().parents[5]
PROVIDER_ROOT = WORKSPACE_ROOT / "apps" / "backend" / "plugins" / "rhino"
BRIDGE_HOST_ENV = "RHINO_BRIDGE_TEST_HOST"
BRIDGE_HOST = (
    Path(os.environ[BRIDGE_HOST_ENV]).resolve()
    if os.environ.get(BRIDGE_HOST_ENV)
    else PROVIDER_ROOT
    / "native"
    / "tests"
    / "BridgeTestHost"
    / "bin"
    / "Release"
    / "net8.0"
    / "BridgeTestHost.dll"
)
RELEASE_ARCHIVE_ENV = "RHINO_RELEASE_ARCHIVE"
HOST_GENERATION = "123e4567-e89b-12d3-a456-426614174000"
CONNECTOR_ID = "ci_" + "1" * 32
SOFTWARE_IDENTITY = "si_" + "4" * 32


class _MemoryStore:
    def __init__(self) -> None:
        self.items: dict[tuple[tuple[str, ...], str], dict[str, object]] = {}

    async def get_item(self, namespace, key):
        return self.items.get((tuple(namespace), key))

    async def put_item(self, namespace, key, value, *, index):
        assert index is False
        self.items[(tuple(namespace), key)] = {"value": value}


def _dotnet_executable() -> str:
    configured = os.environ.get("RHINO_DOTNET_EXE")
    if configured:
        return configured
    executable = shutil.which("dotnet")
    if executable is None:
        raise AssertionError("The deterministic Rhino native test host requires dotnet.")
    return executable


def _read_json_line(process: subprocess.Popen[str], timeout: float) -> dict[str, object]:
    assert process.stdout is not None
    result: queue.Queue[str | BaseException] = queue.Queue(maxsize=1)

    def read_line() -> None:
        try:
            result.put(process.stdout.readline())
        except BaseException as error:  # pragma: no cover - forwarded thread error
            result.put(error)

    threading.Thread(target=read_line, daemon=True).start()
    try:
        line = result.get(timeout=timeout)
    except queue.Empty as error:
        raise AssertionError("The Rhino Provider/native test host did not become ready.") from error
    if isinstance(line, BaseException):
        raise line
    if not line:
        try:
            process.wait(timeout=2.0)
        except subprocess.TimeoutExpired:
            process.poll()
        category = ""
        stderr_text = ""
        if process.returncode is not None and process.stderr is not None:
            try:
                stderr_text = process.stderr.read(2048)
                error_record = json.loads(stderr_text.splitlines()[0])
            except (IndexError, json.JSONDecodeError, OSError):
                error_record = None
            if isinstance(error_record, dict) and error_record.get("kind") == "error":
                candidate = error_record.get("category")
                if isinstance(candidate, str) and candidate in {
                    "invalidStartup",
                    "bridgeRejected",
                    "bridgeUnavailable",
                        "startupFailed",
                    }:
                        category = candidate
        for token in (
            "bridge_" + "a" * 40,
            "provider_" + "b" * 40,
            "bridge_" + "c" * 40,
            "provider_" + "d" * 40,
        ):
            stderr_text = stderr_text.replace(token, "[redacted]")
        detail = category or stderr_text[:240].strip() or (
            f"exit code {process.returncode}"
            if process.returncode is not None
            else "no diagnostic"
        )
        raise AssertionError(
            f"The Rhino Provider/native test host exited before readiness ({detail})."
        )
    value = json.loads(line)
    assert isinstance(value, dict)
    return value


def _free_loopback_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def _extract_release(archive_path: Path, destination: Path) -> tuple[dict, Path]:
    with ZipFile(archive_path) as archive:
        for member in archive.infolist():
            name = member.filename
            path = PurePosixPath(name)
            assert "\\" not in name and not path.is_absolute()
            assert all(part not in ("", ".", "..") for part in path.parts)
        manifest = json.loads(archive.read("manifest.json"))
        archive.extractall(destination)

    yak_path = destination / manifest["native"]["relativePath"]
    with ZipFile(yak_path) as yak:
        target = "net8.0/"
        bridge_dir = destination / "test-native"
        bridge_dir.mkdir()
        for member in yak.namelist():
            if member.startswith(target) and member.lower().endswith((".rhp", ".dll")):
                target_path = bridge_dir / Path(member).name
                target_path.write_bytes(yak.read(member))
    bridge_path = bridge_dir / "RhinoMcpBridge.rhp"
    assert bridge_path.is_file()
    return manifest, bridge_path


def _start_bridge(
    bridge_path: Path,
    *,
    generation: int,
    token: str,
    expected_provider_build_id: str,
    delay_command: str = "",
) -> tuple[subprocess.Popen[str], int]:
    environment = os.environ.copy()
    process = subprocess.Popen(
        [_dotnet_executable(), str(BRIDGE_HOST), str(bridge_path)],
        cwd=PROVIDER_ROOT,
        env=environment,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    assert process.stdin is not None
    process.stdin.write(
        json.dumps(
            {
                "generation": generation,
                "bridgeToken": token,
                "delayCommand": delay_command,
            },
            separators=(",", ":"),
        )
        + "\n"
    )
    process.stdin.flush()
    ready = _read_json_line(process, timeout=10.0)
    assert ready.get("kind") == "bridgeReady"
    assert ready.get("host") == "127.0.0.1"
    assert ready.get("providerBuildId") == expected_provider_build_id
    return process, int(ready["port"])


def _start_provider(
    release_root: Path,
    manifest: dict,
    *,
    generation: int,
    bridge_port: int,
    bridge_token: str,
    provider_token: str,
) -> tuple[subprocess.Popen[str], int]:
    runtime = release_root / "runtime" / "python" / "python.exe"
    provider_port = _free_loopback_port()
    connector = "ci_" + uuid.uuid4().hex
    envelope = {
        "schemaVersion": 1,
        "packageId": "rhino",
        "releaseVersion": manifest["pluginVersion"],
        "providerBuildId": manifest["providerBuildId"],
        "connectorInstanceId": connector,
        "generation": generation,
        "mcp": {
            "host": "127.0.0.1",
            "port": provider_port,
            "path": "/mcp",
            "bearerToken": provider_token,
        },
        "bridge": {
            "host": "127.0.0.1",
            "port": bridge_port,
            "token": bridge_token,
        },
        "contractRoot": str((release_root / "contracts").resolve(strict=True)),
        # Cold CI authentication needs headroom; the delayed command takes 6 seconds.
        "requestTimeoutMs": 5_000,
    }
    safe_environment = {
        key: value
        for key, value in os.environ.items()
        if key.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP"}
    }
    process = subprocess.Popen(
        [str(runtime), "-I", "-s", "-B", "-m", "rhino_mcp.managed_bootstrap"],
        cwd=release_root,
        env=safe_environment,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    assert process.stdin is not None
    process.stdin.write(json.dumps(envelope, separators=(",", ":")))
    process.stdin.close()
    ready = _read_json_line(process, timeout=20.0)
    assert ready == {
        "schemaVersion": 1,
        "kind": "ready",
        "packageId": "rhino",
        "connectorInstanceId": connector,
        "generation": generation,
        "providerBuildId": manifest["providerBuildId"],
        "port": provider_port,
    }
    return process, provider_port


def _stop_process(process: subprocess.Popen[str]) -> None:
    if process.poll() is None:
        process.terminate()
        process.wait(timeout=10)
    for stream in (process.stdin, process.stdout, process.stderr):
        if stream is not None and not stream.closed:
            stream.close()


def _descriptor(
    manifest: dict,
    *,
    generation: int,
    provider_port: int,
    provider_token: str,
) -> ConnectorDescriptorV1:
    return ConnectorDescriptorV1.model_validate(
        {
            "connectorInstanceId": CONNECTOR_ID,
            "packageId": "rhino",
            "pluginVersion": manifest["pluginVersion"],
            "artifactVariantId": manifest["artifactVariantId"],
            "providerBuildId": manifest["providerBuildId"],
            "generation": generation,
            "url": f"http://127.0.0.1:{provider_port}/mcp",
            "bearerToken": provider_token,
            "toolCatalogDigest": manifest["toolCatalogDigest"],
            "softwareIdentity": SOFTWARE_IDENTITY,
        }
    )


def _snapshot(descriptor: ConnectorDescriptorV1, revision: int) -> HostSnapshotV1:
    connector = descriptor.model_dump(by_alias=True, exclude_none=True)
    connector["bearerToken"] = descriptor.bearerToken.get_secret_value()
    return HostSnapshotV1.model_validate(
        {
            "schemaVersion": 1,
            "hostGeneration": HOST_GENERATION,
            "revision": revision,
            "leaseTtlSeconds": 30,
            "connectors": [connector],
        }
    )


@pytest.mark.asyncio
async def test_private_release_discovery_calls_drain_and_generation_replacement(
    tmp_path: Path,
) -> None:
    configured_archive = os.environ.get(RELEASE_ARCHIVE_ENV)
    if not configured_archive:
        pytest.skip("Build and set RHINO_RELEASE_ARCHIVE to run the private-runtime integration.")
    archive_path = Path(configured_archive).resolve()
    assert archive_path.is_file(), "RHINO_RELEASE_ARCHIVE must name the verified release artifact."
    assert BRIDGE_HOST.is_file(), "Build the native Bridge protocol test host before this integration."

    release_root = tmp_path / "release"
    release_root.mkdir()
    manifest, bridge_path = _extract_release(archive_path, release_root)
    connector = CONNECTOR_ID
    store = _MemoryStore()
    preferences = PluginPreferences(
        PublicPluginPreferenceStoreAdapter(type("Client", (), {"store": store})()),
        asyncio.Lock(),
    )
    registry = PluginRegistry()

    first_bridge_token = "bridge_" + "a" * 40
    first_provider_token = "provider_" + "b" * 40
    first_bridge = first_provider = None
    second_bridge = second_provider = None
    try:
        first_bridge, first_bridge_port = _start_bridge(
            bridge_path,
            generation=1,
            token=first_bridge_token,
            expected_provider_build_id=manifest["providerBuildId"],
            delay_command="delete_layer",
        )
        first_provider, first_provider_port = _start_provider(
            release_root,
            manifest,
            generation=1,
            bridge_port=first_bridge_port,
            bridge_token=first_bridge_token,
            provider_token=first_provider_token,
        )
        first_descriptor = _descriptor(
            manifest,
            generation=1,
            provider_port=first_provider_port,
            provider_token=first_provider_token,
        )
        first_snapshot = _snapshot(first_descriptor, revision=1)
        await registry.replace(first_snapshot)

        async with discover_connector(first_descriptor) as discovered:
            assert discovered.digest == manifest["toolCatalogDigest"]
            assert len(discovered.catalog.tools) == 70
            assert await registry.attached(
                HOST_GENERATION, 1, first_descriptor, discovered
            )
            native_names = {
                entry.native_tool_name
                for entry in discovered.catalog.tools_by_adapter_name.values()
            }
            selection = await preferences.read(
                connector,
                native_names,
                package_id="rhino",
                generation=1,
                tool_catalog_digest=discovered.digest,
            )
            assert {
                name
                for name in RHINO_DEFAULT_DISABLED_TOOLS
                if selection.selection(name).enabled
            } == set()

            by_native = {
                entry.native_tool_name: entry
                for entry in discovered.catalog.tools_by_adapter_name.values()
            }
            for name in ("describe_capabilities", "create_layer", "delete_layer"):
                entry = by_native[name]
                wrapped = wrap_plugin_tool(
                    entry.tool,
                    descriptor=first_descriptor,
                    native_name=name,
                    preference_revision=selection.revision,
                    registry=registry,
                    preferences=preferences,
                )
                if name == "describe_capabilities":
                    read_result = await wrapped.ainvoke(
                        {"name": entry.adapter_tool_name, "args": {}, "id": "read-1", "type": "tool_call"}
                    )
                    assert "command_count" in str(read_result)
                elif name == "create_layer":
                    mutation_result = await wrapped.ainvoke(
                        {
                            "name": entry.adapter_tool_name,
                            "args": {"name": "E2E Layer"},
                            "id": "mutation-1",
                            "type": "tool_call",
                        }
                    )
                    assert "Created layer: E2E Layer" in str(mutation_result)
                else:
                    unknown_result = await wrapped.ainvoke(
                        {
                            "name": entry.adapter_tool_name,
                            "args": {"name": "E2E Layer"},
                            "id": "unknown-1",
                            "type": "tool_call",
                        }
                    )
                    assert getattr(unknown_result, "status", None) == "error"
                    assert "no trustworthy result arrived" in str(
                        unknown_result.content
                    )
                    assert "Do not retry automatically" in str(
                        unknown_result.content
                    )
            assert (await registry.status())["connectors"][0]["inFlight"] == 0

        await registry.drain(connector, 1, expected_revision=1)
        assert await registry.eligible() == ()
        with pytest.raises(PluginRuntimeError, match="connectorDraining"):
            await registry.connection(connector, generation=1)

        _stop_process(first_provider)
        first_provider = None
        _stop_process(first_bridge)
        first_bridge = None

        second_bridge_token = "bridge_" + "c" * 40
        second_provider_token = "provider_" + "d" * 40
        second_bridge, second_bridge_port = _start_bridge(
            bridge_path,
            generation=2,
            token=second_bridge_token,
            expected_provider_build_id=manifest["providerBuildId"],
        )
        second_provider, second_provider_port = _start_provider(
            release_root,
            manifest,
            generation=2,
            bridge_port=second_bridge_port,
            bridge_token=second_bridge_token,
            provider_token=second_provider_token,
        )
        second_descriptor = _descriptor(
            manifest,
            generation=2,
            provider_port=second_provider_port,
            provider_token=second_provider_token,
        )
        await registry.replace(_snapshot(second_descriptor, revision=2))
        with pytest.raises(PluginRuntimeError, match="generationChanged"):
            await registry.connection(connector, generation=1)
        async with discover_connector(second_descriptor) as discovered:
            assert len(discovered.catalog.tools) == 70
            assert await registry.attached(
                HOST_GENERATION, 2, second_descriptor, discovered
            )
            assert len(await registry.eligible()) == 1
    finally:
        for process in (second_provider, second_bridge, first_provider, first_bridge):
            if process is not None:
                _stop_process(process)
