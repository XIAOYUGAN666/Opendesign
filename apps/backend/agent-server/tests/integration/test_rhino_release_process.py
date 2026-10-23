"""Exercise a built private Provider through the native protocol host and Agent MCPAdapter."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import queue
import shutil
import socket
import subprocess
import threading
import time
import uuid
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

import pytest
from fastmcp.exceptions import ToolError
from jsonschema_rs import validator_for
from langgraph.store.memory import InMemoryStore

from app.agent.plugin_runtime.discovery import discover_connector
from app.agent.plugin_runtime.execution_gate import wrap_plugin_tool
from app.agent.plugin_runtime.preferences import (
    PluginPreferences,
    PublicPluginPreferenceStoreAdapter,
    RHINO_DEFAULT_DISABLED_TOOLS,
)
from app.agent.plugin_runtime.registry import PluginRegistry, PluginRuntimeError
from app.agent.plugin_runtime.publication import derive_publication
from app.agent.plugin_runtime.run_scope import CapturedPluginInput
from app.agent.plugin_runtime.types import (
    ConnectorDescriptorV2,
    HostSnapshotV2,
    InstalledPluginSubmissionV1,
    SOURCE_IDENTITY,
)
from app.agent.params.middleware.approval.gate import (
    ExecutionAttemptRepository,
    ExecutionGate,
    ExecutionGateError,
    ExecutionPermit,
)
from app.agent.params.middleware.approval.normalizer import ActionNormalizer
from app.agent.params.middleware.approval.types import ActionIdentity


BRIDGE_HOST_ENV = "RHINO_BRIDGE_TEST_HOST"
RELEASE_ARCHIVE_ENV = "RHINO_RELEASE_ARCHIVE"
RELEASE_RECEIPT_ENV = "RHINO_RELEASE_TEST_RECEIPT"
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
        raise AssertionError(
            "The deterministic Rhino native test host requires dotnet."
        )
    return executable


def _read_json_line(
    process: subprocess.Popen[str], timeout: float
) -> dict[str, object]:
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
        raise AssertionError(
            "The Rhino Provider/native test host did not become ready."
        ) from error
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
        detail = (
            category
            or stderr_text[:240].strip()
            or (
                f"exit code {process.returncode}"
                if process.returncode is not None
                else "no diagnostic"
            )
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


async def _wait_for_delayed_dispatch(process: subprocess.Popen[str]) -> None:
    deadline = time.monotonic() + 10.0
    previous_running = None
    while time.monotonic() < deadline:
        status = await asyncio.to_thread(
            _read_json_line, process, max(0.1, deadline - time.monotonic())
        )
        if status.get("state") == "running" and status.get("inFlight") == 1:
            sequence = status["sequence"]
            # Two periodic frames distinguish the delayed deletion from any
            # queued single frame of the preceding immediate create command.
            if previous_running is not None and sequence == previous_running + 1:
                return
            previous_running = sequence
        else:
            previous_running = None
    raise AssertionError("The delayed native test command was not observed running.")


def _digest(payload: bytes) -> str:
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _extract_artifact(
    archive_path: Path, receipt_path: Path, destination: Path
) -> dict:
    # Explicit unsigned test input only; this does not exercise publisher trust.
    receipt = json.loads(receipt_path.read_bytes())
    payload = archive_path.read_bytes()
    assert len(payload) == receipt["archive"]["byteLength"]
    assert _digest(payload) == receipt["archive"]["sha256"]
    with ZipFile(archive_path) as archive:
        for member in archive.infolist():
            name = member.filename
            path = PurePosixPath(name)
            assert "\\" not in name and not path.is_absolute()
            assert all(part not in ("", ".", "..") for part in path.parts)
        assert len(archive.namelist()) == len(set(archive.namelist()))
        manifest = json.loads(archive.read("release.json"))
        assert manifest == receipt["release"]
        inventory_bytes = archive.read("files.json")
        assert _digest(inventory_bytes) == manifest["filesDigest"]
        inventory = json.loads(inventory_bytes)["files"]
        assert {entry["path"] for entry in inventory} == set(archive.namelist()) - {
            "files.json",
            "release.json",
        }
        for entry in inventory:
            content = archive.read(entry["path"])
            assert len(content) == entry["byteLength"]
            assert _digest(content) == entry["sha256"]
        plugin = json.loads(archive.read("plugin.json"))
        extension = plugin["extensions"]["io.github.xiaoyugan666.native"]
        assert plugin["name"] == manifest["packageId"]
        assert plugin["version"] == manifest["pluginVersion"]
        assert extension["entrypoint"] == manifest["entrypoint"]
        assert extension["module"] == manifest["module"]
        assert (
            extension["startupEnvelopeVersion"]
            == manifest["startupEnvelopeVersion"]
            == 2
        )
        assert manifest["entrypoint"] in archive.namelist()
        archive.extractall(destination)
    return manifest


def _extract_release(archive_path: Path, destination: Path) -> tuple[dict, Path]:
    manifest = _extract_artifact(
        archive_path,
        Path(os.environ[RELEASE_RECEIPT_ENV]).resolve(strict=True),
        destination,
    )
    assert manifest["packageId"] == "rhino"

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
    environment = _safe_environment()
    bridge_host = Path(os.environ[BRIDGE_HOST_ENV]).resolve(strict=True)
    process = subprocess.Popen(
        [_dotnet_executable(), str(bridge_host), str(bridge_path)],
        cwd=bridge_path.parent,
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
    try:
        ready = _read_json_line(process, timeout=10.0)
        assert ready.get("kind") == "bridgeReady"
        assert ready.get("host") == "127.0.0.1"
        assert ready.get("providerBuildId") == expected_provider_build_id
        return process, int(ready["port"])
    except BaseException:
        _stop_process(process)
        raise


def _safe_environment() -> dict[str, str]:
    return {
        key: value
        for key, value in os.environ.items()
        if key.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP"}
    }


def _start_provider(
    release_root: Path,
    manifest: dict,
    *,
    generation: int,
    bridge_port: int = 0,
    bridge_token: str = "",
    provider_token: str,
    mode: str = "execution",
) -> tuple[subprocess.Popen[str], int]:
    runtime = release_root / manifest["entrypoint"]
    provider_port = _free_loopback_port()
    connector = CONNECTOR_ID
    envelope = {
        "schemaVersion": 2,
        "mode": mode,
        "providerBuildId": manifest["providerBuildId"],
        "connectorInstanceId": connector,
        "generation": generation,
        "bind": {
            "host": "127.0.0.1",
            "port": provider_port,
            "path": "/mcp",
        },
        "bearerToken": provider_token,
        "configuration": {},
        "data": {"stateDirectory": str(release_root / "state")},
        "software": {"safeIdentity": SOFTWARE_IDENTITY, "build": "8.26.25349.19001"},
        "nativeContext": {
            "host": "127.0.0.1",
            "port": bridge_port,
            "token": bridge_token,
            "generation": 1,
            "providerBuildId": manifest["providerBuildId"],
            "contractDigest": manifest.get("native", {}).get("contractDigest", ""),
        },
    }
    if mode == "metadata":
        for key in ("configuration", "data", "software", "nativeContext"):
            envelope.pop(key)
    startup_schema = json.loads(
        (release_root / "startup-envelope.schema.json").read_bytes()
    )
    assert validator_for(startup_schema).is_valid(envelope)
    process = subprocess.Popen(
        [str(runtime), "-I", "-s", "-B", "-m", manifest["module"]],
        cwd=release_root,
        env=_safe_environment(),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    assert process.stdin is not None
    process.stdin.write(json.dumps(envelope, separators=(",", ":")))
    process.stdin.close()
    try:
        ready = _read_json_line(process, timeout=20.0)
        assert ready == {
            "schemaVersion": 2,
            "kind": "ready",
            "mode": mode,
            "connectorInstanceId": connector,
            "generation": generation,
            "providerBuildId": manifest["providerBuildId"],
            "port": provider_port,
        }
        return process, provider_port
    except BaseException:
        _stop_process(process)
        raise


def _stop_process(process: subprocess.Popen[str]) -> None:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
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
    connection_state: str = "connected",
) -> ConnectorDescriptorV2:
    return ConnectorDescriptorV2.model_validate(
        {
            "connectorInstanceId": CONNECTOR_ID,
            "identity": {
                "sourceIdentity": SOURCE_IDENTITY,
                "packageId": manifest["packageId"],
            },
            "pluginVersion": manifest["pluginVersion"],
            "artifactVariantId": manifest["artifactVariantId"],
            "providerBuildId": manifest["providerBuildId"],
            "generation": generation,
            "url": f"http://127.0.0.1:{provider_port}/mcp",
            "bearerToken": provider_token,
            "toolCatalogDigest": manifest["toolCatalogDigest"],
            "softwareIdentity": SOFTWARE_IDENTITY,
            "configurationRevision": 1,
            "resourceRevision": 1,
            "secretRevision": 0,
            "connectionState": connection_state,
        }
    )


def _snapshot(descriptor: ConnectorDescriptorV2, revision: int) -> HostSnapshotV2:
    connector = descriptor.model_dump(by_alias=True, exclude_none=True)
    connector["bearerToken"] = descriptor.bearerToken.get_secret_value()
    resource = PluginRegistry.resource(descriptor).model_dump()
    return HostSnapshotV2.model_validate(
        {
            "schemaVersion": 2,
            "hostGeneration": HOST_GENERATION,
            "revision": revision,
            "leaseTtlSeconds": 30,
            "connectors": [connector],
            "installations": [
                {
                    "resource": resource,
                    "enabled": True,
                    "generation": descriptor.generation,
                }
            ],
            "executionObservations": [],
        }
    )


@pytest.mark.asyncio
async def test_private_release_discovery_calls_drain_and_generation_replacement(
    tmp_path: Path,
) -> None:
    configured_archive = os.environ.get(RELEASE_ARCHIVE_ENV)
    if not configured_archive:
        pytest.skip(
            "Build and set RHINO_RELEASE_ARCHIVE to run the private-runtime integration."
        )
    archive_path = Path(configured_archive).resolve()
    assert archive_path.is_file(), (
        "RHINO_RELEASE_ARCHIVE must name the verified release artifact."
    )
    assert os.environ.get(RELEASE_RECEIPT_ENV), (
        "Explicit unsigned test receipt is required."
    )
    assert os.environ.get(BRIDGE_HOST_ENV), "Explicit native test sidecar is required."
    assert Path(os.environ[BRIDGE_HOST_ENV]).is_file()

    release_root = tmp_path / "release"
    release_root.mkdir()
    manifest, bridge_path = _extract_release(archive_path, release_root)
    # The child sees installed files only. The separately supplied TestHost is a
    # deterministic sidecar, not a real Rhino process or an OS ACL sandbox.
    assert not (release_root / "apps").exists()
    assert not (release_root / "plugins").exists()
    connector = CONNECTOR_ID
    store = _MemoryStore()
    preferences = PluginPreferences(
        PublicPluginPreferenceStoreAdapter(type("Client", (), {"store": store})()),
        asyncio.Lock(),
    )
    registry = PluginRegistry()
    gate_store = InMemoryStore()
    gate = ExecutionGate(ExecutionAttemptRepository(gate_store))
    unknown_dispatches: list[str] = []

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
        configuration_schema = json.loads(
            (release_root / "configuration.schema.json").read_bytes()
        )
        publication = derive_publication(
            InstalledPluginSubmissionV1.model_validate(
                {
                    **PluginRegistry.resource(first_descriptor).model_dump(),
                    "schemaVersion": 1,
                    "configuration": {
                        "schemaVersion": 1,
                        "packageId": "rhino",
                        "revision": 1,
                        "effectiveResourceRevision": 1,
                        "pendingApply": False,
                        "configurationSchema": configuration_schema,
                        "ordinarySchema": configuration_schema,
                        "values": {},
                        "secretSlots": [],
                    },
                    "tools": json.loads(
                        (release_root / "tool-preview.json").read_bytes()
                    )["tools"],
                }
            )
        )
        await registry.publish(publication)
        preview = await registry.preview("rhino")
        first_snapshot = _snapshot(first_descriptor, revision=1)
        await registry.replace(first_snapshot)

        async with discover_connector(
            first_descriptor, expected_digest=manifest["toolCatalogDigest"]
        ) as discovered:
            assert discovered.digest == manifest["toolCatalogDigest"]
            assert len(discovered.catalog.tools) == 70
            client = discovered.client.clients[first_descriptor.connectorInstanceId]
            assert len(await client.list_resources()) == 1
            assert len(await client.list_resource_templates()) == 3
            assert len(await client.list_prompts()) == 2
            assert await registry.attached(
                HOST_GENERATION, 1, first_descriptor, discovered
            )
            selection = await preferences.read(first_descriptor.identity, preview)
            assert {
                name
                for name in RHINO_DEFAULT_DISABLED_TOOLS
                if selection.selection(name).permission != "disabled"
            } == set()
            scope_ref = "ps_" + uuid.uuid4().hex
            await registry.pin_inputs(
                uuid.uuid4(),
                scope_ref,
                HOST_GENERATION,
                1,
                [CapturedPluginInput(preview, first_descriptor, selection)],
                expected_previews=(preview,),
            )

            by_native = {
                entry.native_tool_name: entry
                for entry in discovered.catalog.tools_by_adapter_name.values()
            }
            for disabled_name in RHINO_DEFAULT_DISABLED_TOOLS:
                disabled = wrap_plugin_tool(
                    by_native[disabled_name].tool,
                    descriptor=first_descriptor,
                    native_name=disabled_name,
                    registry=registry,
                    frozen_selection=selection.selection(disabled_name),
                    scope_ref=scope_ref,
                )
                # Invoke the coroutine before schema coercion: disabled admission
                # rejects without evaluating any dangerous tool arguments.
                with pytest.raises(PluginRuntimeError, match="toolBlocked"):
                    await disabled.coroutine()
            for name in ("describe_capabilities", "create_layer", "delete_layer"):
                entry = by_native[name]
                wrapped = wrap_plugin_tool(
                    entry.tool,
                    descriptor=first_descriptor,
                    native_name=name,
                    registry=registry,
                    frozen_selection=selection.selection(name),
                    scope_ref=scope_ref,
                )
                if name == "describe_capabilities":
                    read_result = await wrapped.ainvoke(
                        {
                            "name": entry.adapter_tool_name,
                            "args": {},
                            "id": "read-1",
                            "type": "tool_call",
                        }
                    )
                    assert "command_count" in str(read_result)
                elif name == "create_layer":
                    mutation_call = {
                        "name": entry.adapter_tool_name,
                        "args": {"name": "E2E Layer"},
                        "id": "mutation-1",
                        "type": "tool_call",
                    }
                    action = ActionNormalizer().normalize(
                        mutation_call, mcp_registry=discovered.catalog
                    )
                    identity = ActionIdentity(
                        str(uuid.uuid4()),
                        str(uuid.uuid4()),
                        mutation_call["id"],
                        str(uuid.uuid4()),
                        1,
                        1,
                        action.normalized_action_hash,
                    )
                    mutation_result = await gate.dispatch(
                        action=action,
                        identity=identity,
                        permit=ExecutionPermit.issue(
                            permit_id=uuid.uuid4(), identity=identity
                        ),
                        handler=lambda: wrapped.ainvoke(mutation_call),
                    )
                    assert "Created layer: E2E Layer" in str(mutation_result)
                else:
                    unknown_call = {
                        "name": entry.adapter_tool_name,
                        "args": {"name": "E2E Layer"},
                        "id": "unknown-1",
                        "type": "tool_call",
                    }
                    unknown_action = ActionNormalizer().normalize(
                        unknown_call, mcp_registry=discovered.catalog
                    )
                    unknown_identity = ActionIdentity(
                        str(uuid.uuid4()),
                        str(uuid.uuid4()),
                        unknown_call["id"],
                        str(uuid.uuid4()),
                        1,
                        1,
                        unknown_action.normalized_action_hash,
                    )
                    unknown_permit = ExecutionPermit.issue(
                        permit_id=uuid.uuid4(), identity=unknown_identity
                    )

                    async def dispatch_unknown():
                        unknown_dispatches.append(unknown_call["id"])
                        return await wrapped.ainvoke(unknown_call)

                    task = asyncio.create_task(
                        gate.dispatch(
                            action=unknown_action,
                            identity=unknown_identity,
                            permit=unknown_permit,
                            handler=dispatch_unknown,
                        )
                    )
                    # Wait for the real Provider lifecycle frame confirming dispatch,
                    # then end only the owned deterministic sidecar mid-command.
                    await _wait_for_delayed_dispatch(first_provider)
                    _stop_process(first_bridge)
                    first_bridge = None
                    with pytest.raises(
                        ExecutionGateError, match="EXECUTION_RESULT_UNKNOWN"
                    ):
                        await task
                    with pytest.raises(
                        ExecutionGateError, match="EXECUTION_RESULT_UNKNOWN"
                    ):
                        await gate.dispatch(
                            action=unknown_action,
                            identity=unknown_identity,
                            permit=unknown_permit,
                            handler=dispatch_unknown,
                        )
                    assert unknown_dispatches == ["unknown-1"]
                    # Provider sticky unknown blocks even an independent later call.
                    with pytest.raises(ToolError, match="unknown|trustworthy|retry"):
                        await client.call_tool("describe_capabilities", {})
            assert (await registry.status())["connectors"][0]["inFlight"] == 0

        await registry.drain(connector, 1, expected_revision=1)
        assert await registry.eligible() == ()
        with pytest.raises(PluginRuntimeError, match="connectorDraining"):
            await registry.connection(connector, generation=1)

        _stop_process(first_provider)
        first_provider = None

        second_bridge_token = "bridge_" + "c" * 40
        second_provider_token = "provider_" + "d" * 40
        second_bridge, second_bridge_port = _start_bridge(
            bridge_path,
            generation=1,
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
        async with discover_connector(
            second_descriptor, expected_digest=manifest["toolCatalogDigest"]
        ) as discovered:
            assert len(discovered.catalog.tools) == 70
            assert await registry.attached(
                HOST_GENERATION, 2, second_descriptor, discovered
            )
            assert len(await registry.eligible()) == 1
            # Reconnection never clears the prior durable attempt claim.
            reconnect_gate = ExecutionGate(ExecutionAttemptRepository(gate_store))
            with pytest.raises(ExecutionGateError, match="EXECUTION_RESULT_UNKNOWN"):
                await reconnect_gate.dispatch(
                    action=unknown_action,
                    identity=unknown_identity,
                    permit=unknown_permit,
                    handler=dispatch_unknown,
                )
            assert unknown_dispatches == ["unknown-1"]
            records = await gate_store.asearch(
                ("approval", "execution-attempts", unknown_identity.thread_id)
            )
            assert len(records) == 1 and records[0].value["state"] == "unknown"
            with pytest.raises(
                PluginRuntimeError,
                match="generationChanged|scopeUnavailable|connectorUnavailable",
            ):
                async with registry.admit_scope(first_descriptor, scope_ref=scope_ref):
                    pytest.fail("The old generation must never dispatch.")
    finally:
        for process in (second_provider, second_bridge, first_provider, first_bridge):
            if process is not None:
                _stop_process(process)
