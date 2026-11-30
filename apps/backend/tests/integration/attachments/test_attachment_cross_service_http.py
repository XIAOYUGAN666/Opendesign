import asyncio
import json
import os
import socket
import subprocess
import threading
import time
from pathlib import Path

import uvicorn

from tests.integration.attachments.test_attachment_api import attachment_client, upload
from tests.integration.workspaces.test_workspace_runtime_binding import AGENT_TOKEN, PUBLIC_TOKEN, _headers

__all__ = ["attachment_client"]


def test_real_http_and_separate_agent_environment(attachment_client):
    client, scope = attachment_client
    identifier = upload(client, scope, payload=b"cross-unit attachment evidence")
    assert (
        client.post(
            f"/api/v1/attachments/{identifier}/seal", headers=_headers(PUBLIC_TOKEN)
        ).status_code
        == 200
    )
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]

    # Existing TestClient owns lifespan; requests run on its portal loop so DB pools
    # are not reused across event loops. Uvicorn provides the real HTTP boundary.
    async def proxy(scope, receive, send):
        from functools import partial

        import anyio

        loop = asyncio.get_running_loop()

        async def remote_receive():
            return await asyncio.wrap_future(asyncio.run_coroutine_threadsafe(receive(), loop))

        async def remote_send(message):
            await asyncio.wrap_future(asyncio.run_coroutine_threadsafe(send(message), loop))

        await anyio.to_thread.run_sync(
            partial(client.portal.call, client.app, scope, remote_receive, remote_send)
        )

    server = uvicorn.Server(
        uvicorn.Config(proxy, host="127.0.0.1", port=port, lifespan="off", log_level="error")
    )
    thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.05)
        assert server.started
        agent = Path(__file__).resolve().parents[3]
        environment = {
            **os.environ,
            "ATTACHMENT_HTTP_FIXTURE": json.dumps(
                {
                    "url": f"http://127.0.0.1:{port}",
                    "scope": scope,
                    "id": identifier,
                    "token": AGENT_TOKEN,
                }
            ),
            "LANGSMITH_TRACING": "false",
        }
        result = subprocess.run(
            ["uv", "run", "--frozen", "python", "-m", "tests.fixtures.attachment_http_probe"],
            cwd=agent,
            env=environment,
            capture_output=True,
            check=False,
            text=True,
            timeout=60,
        )
        assert result.returncode == 0, result.stderr[-2000:]
        assert "passed" in result.stdout
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        listener.close()
        assert not thread.is_alive()
