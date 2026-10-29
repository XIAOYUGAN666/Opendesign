"""Start/observe an independently built fixture; never import its connector package.

The external fixture project owns its tools/schema/runtime/lock. These tests use
only staged bytes, controlled stdin and the official loopback MCP client.
"""

from __future__ import annotations

import asyncio
import json
import os
import socket
import subprocess
import tempfile
import uuid
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

from app.agent.plugin_runtime.types import ConnectorDescriptorV1

# Keep default stages alive across shared cached contexts, then let stdlib clean at exit.
_staging_owners: list[tempfile.TemporaryDirectory] = []


def fixture_source_root() -> Path:
    configured = os.environ.get("MANAGED_PLUGIN_FIXTURE_SOURCE")
    return (
        Path(configured)
        if configured
        else Path(__file__).resolve().parents[6]
        / "opendesign-plugins/tests/fixtures/fixture-engineering"
    )


@lru_cache(maxsize=1)
def fixture_staged_root() -> Path:
    configured = os.environ.get("MANAGED_PLUGIN_FIXTURE_STAGED")
    if configured:
        return Path(configured)
    connector = fixture_source_root() / "connector"
    interpreter = connector / ".venv/Scripts/python.exe"
    if not interpreter.is_file():
        raise RuntimeError(
            "Sync the independent fixture connector with uv sync --frozen --extra test --extra build"
        )
    owner = tempfile.TemporaryDirectory(prefix="managed-plugin-fixture-")
    output = Path(owner.name) / "build"
    # Never install dependencies in Agent or P root; consume the independently synced project.
    try:
        subprocess.run(
            [
                str(interpreter),
                "-B",
                "-m",
                "scripts.build_fixture",
                "--output",
                str(output),
            ],
            cwd=connector,
            check=True,
            stdout=subprocess.DEVNULL,
        )
    except BaseException:
        owner.cleanup()
        raise
    _staging_owners.append(owner)
    return output / "artifact"


def typed_fixture_declarations() -> list[dict]:
    return json.loads((fixture_staged_root() / "tool-preview.json").read_text("utf-8"))[
        "tools"
    ]


@asynccontextmanager
async def managed_fixture(*, mode="metadata", package_id="fixture-engineering"):
    staged = fixture_staged_root()
    build = json.loads((staged / "fixture-build.json").read_text("utf-8"))
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    connector = "ci_" + uuid.uuid4().hex
    token = uuid.uuid4().hex + uuid.uuid4().hex
    runtime_mode = "runtime" if mode == "execution" else mode
    binding = {
        "packageId": package_id,
        "releaseDigest": "sha256:" + "a" * 64,
        "connectorInstanceId": connector,
        "generation": 1,
        "configurationRevision": 1,
        "secretRevision": 0,
    }
    envelope = {
        "schemaVersion": 3,
        "mode": runtime_mode,
        "binding": binding,
        "bind": {"host": "127.0.0.1", "port": port, "path": "/mcp"},
        "bearerToken": token,
        "connectorBuildId": build["connectorBuildId"],
        "configuration": {"lifecycleTestState": "unknown"}
        if runtime_mode == "runtime"
        else {},
        "secrets": [],
        "dataDirectory": None,
        "nativePeer": None,
    }
    with tempfile.TemporaryDirectory(prefix="synthetic-fixture-state-") as state:
        if runtime_mode == "runtime":
            envelope["dataDirectory"] = state
        env = {
            key: os.environ[key]
            for key in (
                "SystemRoot",
                "WINDIR",
                "TEMP",
                "TMP",
                "USERPROFILE",
                "APPDATA",
                "LOCALAPPDATA",
            )
            if key in os.environ
        }
        process = await asyncio.create_subprocess_exec(
            str(staged / "runtime/python/python.exe"),
            "-I",
            "-s",
            "-B",
            "-m",
            "fixture_engineering.managed_bootstrap",
            cwd=staged,
            env=env,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            process.stdin.write(
                json.dumps(envelope, separators=(",", ":")).encode() + b"\n"
            )
            await process.stdin.drain()
            raw = await asyncio.wait_for(process.stdout.readline(), 30)
            if not raw:
                raise RuntimeError("fixtureStartFailed")
            ready = json.loads(raw)
            if ready != {
                "schemaVersion": 3,
                "kind": "ready",
                "binding": binding,
                "connectorBuildId": build["connectorBuildId"],
                "port": port,
            }:
                raise RuntimeError("invalidFixtureReady")
            descriptor = ConnectorDescriptorV1.model_validate(
                {
                    "connectorInstanceId": connector,
                    "packageId": package_id,
                    "pluginVersion": "0.1.0",
                    "artifactVariantId": "windows-x86_64-synthetic",
                    "connectorBuildId": build["connectorBuildId"],
                    "generation": 1,
                    "url": f"http://127.0.0.1:{port}/mcp",
                    "bearerToken": token,
                    "toolCatalogDigest": build["toolCatalogDigest"],
                }
            )
            yield descriptor, Path(state), ready
        finally:
            if process.returncode is None:
                process.kill()
            await process.wait()
