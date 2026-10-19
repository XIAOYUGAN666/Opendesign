"""Readiness retries transient HTTP framing errors; it never accepts them."""

from socketserver import BaseRequestHandler, TCPServer
from threading import Thread
from types import SimpleNamespace
from urllib.request import ProxyHandler, build_opener

import pytest

from tests.support import agent_server_process as owner


@pytest.mark.parametrize("persistent", [False, True])
def test_readiness_requires_real_http_success_after_malformed_reply(
    tmp_path, monkeypatch, persistent
):
    attempts = []
    stopped = []

    class Handler(BaseRequestHandler):
        def handle(self):
            self.request.recv(4096)
            attempts.append(1)
            response = (
                b"GET /ok HTTP/1.1\r\n\r\n"
                if persistent or len(attempts) == 1
                else b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n"
            )
            self.request.sendall(response)

    output = tmp_path / "server.log"
    output.write_text("synthetic readiness transport\n", encoding="utf-8")
    monkeypatch.setattr(owner, "_extend_windows_process_tree", lambda tree: tree)
    monkeypatch.setattr(owner, "urlopen", build_opener(ProxyHandler({})).open)
    monkeypatch.setattr(owner, "STARTUP_TIMEOUT_SECONDS", 0.4)
    with TCPServer(("127.0.0.1", 0), Handler) as listener:
        thread = Thread(target=listener.serve_forever, daemon=True)
        thread.start()
        server = SimpleNamespace(
            url=f"http://127.0.0.1:{listener.server_address[1]}",
            ui_token="synthetic-test-only",
            process=SimpleNamespace(poll=lambda: None),
            owned_processes=[],
            output_path=output,
            stop=lambda: stopped.append(True),
        )
        try:
            if persistent:
                with pytest.raises(TimeoutError, match="before the deadline"):
                    owner._wait_until_ready(server)
                assert stopped == [True]
            else:
                owner._wait_until_ready(server)
                assert not stopped
            assert len(attempts) >= 2
        finally:
            listener.shutdown()
            thread.join(timeout=2)
            assert not thread.is_alive()


@pytest.mark.parametrize("missing", ["checkpoint", "blobs", "writes"])
def test_fixture_flush_waits_for_every_current_shard(tmp_path, monkeypatch, missing):
    directory = tmp_path / ".langgraph_api"
    directory.mkdir()
    values = {
        "checkpoint": b"checkpoint-2",
        "blobs": b"final value",
        "writes": b"interrupt-2",
    }
    paths = {
        name: directory / f".langgraph_checkpoint.{index}.pckl"
        for name, index in [("checkpoint", 1), ("writes", 2), ("blobs", 3)]
    }
    for name, path in paths.items():
        path.write_bytes(b"older fixture state" if name == missing else values[name])
    polls = []

    def flush(_seconds):
        polls.append(missing)
        paths[missing].write_bytes(values[missing])

    monkeypatch.setattr(
        owner, "time", SimpleNamespace(monotonic=lambda: 0, sleep=flush)
    )
    owner.wait_for_fixture_checkpoint(
        SimpleNamespace(output_path=tmp_path / "server.log"),
        "checkpoint-2",
        blob_markers=(b"final value",),
        write_markers=(b"interrupt-2",),
    )
    assert polls == [missing], "a current checkpoint header alone cannot admit a disk copy"


def test_fixture_flush_never_accepts_missing_channel_values(tmp_path, monkeypatch):
    directory = tmp_path / ".langgraph_api"
    directory.mkdir()
    for index, value in [
        (1, b"checkpoint-2"), (2, b"interrupt-2"), (3, b"older values")
    ]:
        (directory / f".langgraph_checkpoint.{index}.pckl").write_bytes(value)
    now = [0.0]

    def advance(_seconds):
        now[0] = 26.0

    monkeypatch.setattr(
        owner, "time", SimpleNamespace(monotonic=lambda: now[0], sleep=advance)
    )
    with pytest.raises(AssertionError, match="flush did not complete"):
        owner.wait_for_fixture_checkpoint(
            SimpleNamespace(output_path=tmp_path / "server.log"),
            "checkpoint-2",
            blob_markers=(b"final value",),
            write_markers=(b"interrupt-2",),
        )
