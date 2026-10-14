"""Real HTTP/auth boundary for the Rust Host joint-test process."""

import json
import queue
import socket
import subprocess
import sys
import threading
import uuid
from pathlib import Path

import httpx


def test_production_control_routes_over_owned_http_process():
    token = uuid.uuid4().hex
    process = subprocess.Popen(
        [sys.executable, "-B", "-m", "tests.fixtures.plugin_control_http_server"],
        cwd=Path(__file__).resolve().parents[2],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert process.stdin is not None and process.stdout is not None
        process.stdin.write(json.dumps({"token": token, "port": 0}) + "\n")
        process.stdin.flush()
        ready = queue.Queue()
        threading.Thread(
            target=lambda: ready.put(process.stdout.readline()), daemon=True
        ).start()
        port = json.loads(ready.get(timeout=15))["port"]
        snapshot = {
            "schemaVersion": 2,
            "hostGeneration": str(uuid.uuid4()),
            "revision": 1,
            "leaseTtlSeconds": 30,
            "connectors": [],
            "installations": [],
            "executionObservations": [],
        }
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=5) as client:
            assert (
                client.put(
                    "/plugin-runtime/host-snapshot",
                    json=snapshot,
                    headers={"Authorization": "Bearer rejected-test-token"},
                ).status_code
                == 403
            )
            response = client.put(
                "/plugin-runtime/host-snapshot",
                json=snapshot,
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response.status_code == 200
            result = response.json()
            assert result["hostGeneration"] == snapshot["hostGeneration"]
            assert result["revision"] == 1
    finally:
        if process.stdin:
            process.stdin.close()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
        for stream in (process.stdout, process.stderr):
            if stream:
                stream.close()


def test_owned_server_shutdown_is_bounded_with_an_incomplete_control_request():
    token = uuid.uuid4().hex
    process = subprocess.Popen(
        [sys.executable, "-B", "-m", "tests.fixtures.plugin_control_http_server"],
        cwd=Path(__file__).resolve().parents[2],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    connection = None
    try:
        assert process.stdin is not None and process.stdout is not None
        process.stdin.write(json.dumps({"token": token, "port": 0}) + "\n")
        process.stdin.flush()
        ready = queue.Queue()
        threading.Thread(
            target=lambda: ready.put(process.stdout.readline()), daemon=True
        ).start()
        port = json.loads(ready.get(timeout=15))["port"]
        connection = socket.create_connection(("127.0.0.1", port), timeout=5)
        connection.sendall(
            (
                f"PUT /plugin-runtime/host-snapshot HTTP/1.1\r\n"
                f"Host: 127.0.0.1:{port}\r\n"
                f"Authorization: Bearer {token}\r\n"
                "Content-Type: application/json\r\n"
                "Content-Length: 100\r\n\r\n{"
            ).encode("ascii")
        )
        # A second completed request proves the server has processed this connection;
        # the first request is still waiting for its advertised body bytes.
        with httpx.Client(timeout=5) as client:
            assert (
                client.get(
                    f"http://127.0.0.1:{port}/plugin-runtime/status",
                    headers={"Authorization": f"Bearer {token}"},
                ).status_code
                == 200
            )
        process.stdin.close()
        assert process.wait(timeout=4) == 0
    finally:
        if process.stdin:
            process.stdin.close()
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)
        if connection:
            connection.close()
        for stream in (process.stdout, process.stderr):
            if stream:
                stream.close()
