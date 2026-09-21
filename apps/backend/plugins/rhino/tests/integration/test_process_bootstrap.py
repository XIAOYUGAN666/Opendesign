"""The managed module consumes one bounded stdin envelope and reports only readiness."""

from __future__ import annotations

import json
import os
import queue
import signal
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from rhino_mcp.build_identity import PROVIDER_BUILD_ID
from rhino_mcp.managed_bootstrap import MAX_STARTUP_BYTES
from tests.fixtures.bridge_contract import FakeBridge


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONTRACT_ROOT = PROJECT_ROOT / "contracts"
PROVIDER_TOKEN = "test-provider-token-0123456789abcdef"
BRIDGE_TOKEN = "test-bridge-token-0123456789abcdef"


def _free_port() -> int:
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def _environment_without_plugin_overrides() -> dict[str, str]:
    return {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("RHINO_MCP_", "UVICORN_"))
    }


def _start_process(payload: bytes) -> subprocess.Popen[bytes]:
    options: dict[str, object] = {}
    if sys.platform == "win32":
        options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        options["start_new_session"] = True
    process = subprocess.Popen(
        [sys.executable, "-I", "-s", "-m", "rhino_mcp.managed_bootstrap"],
        cwd=PROJECT_ROOT,
        env=_environment_without_plugin_overrides(),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        **options,
    )
    assert process.stdin is not None
    process.stdin.write(payload)
    process.stdin.close()
    process.stdin = None
    return process


def _envelope(bridge_port: int, mcp_port: int) -> bytes:
    return json.dumps(
        {
            "schemaVersion": 1,
            "packageId": "rhino",
            "releaseVersion": "0.1.0",
            "providerBuildId": PROVIDER_BUILD_ID,
            "connectorInstanceId": "ci_0123456789abcdef0123456789abcdef",
            "generation": 1,
            "mcp": {
                "host": "127.0.0.1",
                "port": mcp_port,
                "path": "/mcp",
                "bearerToken": PROVIDER_TOKEN,
            },
            "bridge": {
                "host": "127.0.0.1",
                "port": bridge_port,
                "token": BRIDGE_TOKEN,
            },
            "contractRoot": str(CONTRACT_ROOT.resolve()),
            "requestTimeoutMs": 15000,
        }
    ).encode("utf-8")


def _read_ready_line(process: subprocess.Popen[bytes], timeout: float = 15) -> bytes:
    assert process.stdout is not None
    ready: queue.Queue[bytes] = queue.Queue()
    reader = threading.Thread(
        target=lambda: ready.put(process.stdout.readline()),
        daemon=True,
    )
    reader.start()
    return ready.get(timeout=timeout)


def _stop_process(process: subprocess.Popen[bytes]) -> tuple[bytes, bytes, bool]:
    if process.poll() is None:
        if sys.platform == "win32":
            process.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            process.send_signal(signal.SIGINT)
    try:
        stdout, stderr = process.communicate(timeout=5)
        return stdout, stderr, True
    except subprocess.TimeoutExpired:
        process.kill()
        stdout, stderr = process.communicate(timeout=5)
        return stdout, stderr, False


@pytest.mark.skipif(
    sys.platform != "win32", reason="managed process flags are Windows-native"
)
def test_process_bootstrap_reads_one_envelope_and_emits_one_safe_ready_record() -> None:
    with FakeBridge() as bridge:
        process = _start_process(_envelope(bridge.endpoint[1], _free_port()))
        try:
            line = _read_ready_line(process)
            ready = json.loads(line)
            assert ready == {
                "schemaVersion": 1,
                "kind": "ready",
                "packageId": "rhino",
                "connectorInstanceId": "ci_0123456789abcdef0123456789abcdef",
                "generation": 1,
                "providerBuildId": PROVIDER_BUILD_ID,
                "port": ready["port"],
            }
            assert ready["port"] >= 1024
            assert PROVIDER_TOKEN.encode() not in line
            assert BRIDGE_TOKEN.encode() not in line
        finally:
            remaining_stdout, stderr, stopped_without_force_kill = _stop_process(
                process
            )

        assert stopped_without_force_kill, (
            "managed provider ignored its shutdown signal"
        )
        assert process.returncode is not None
        assert remaining_stdout == b""
        assert PROVIDER_TOKEN.encode() not in stderr
        assert BRIDGE_TOKEN.encode() not in stderr


@pytest.mark.skipif(
    sys.platform != "win32", reason="managed process flags are Windows-native"
)
def test_oversized_process_envelope_fails_before_any_listener_is_opened() -> None:
    process = _start_process(b" " * (MAX_STARTUP_BYTES + 1))
    stdout, stderr = process.communicate(timeout=15)

    assert process.returncode != 0
    assert stdout == b""
    assert b"invalidStartup" in stderr
    assert PROVIDER_TOKEN.encode() not in stderr
    assert BRIDGE_TOKEN.encode() not in stderr
