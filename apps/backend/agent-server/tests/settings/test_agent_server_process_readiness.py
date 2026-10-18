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
