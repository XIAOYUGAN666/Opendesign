"""Owned test process exposing production plugin control routes, never a runtime."""

import asyncio
import json
import os
import socket
import sys
import uuid

import uvicorn
from starlette.applications import Starlette


async def main() -> None:
    settings = json.loads(sys.stdin.buffer.readline(65537))
    if set(settings) != {"token", "port"} or settings["port"] != 0:
        raise ValueError("invalid test configuration")
    token = settings["token"]
    if not isinstance(token, str) or not token or len(token) > 256:
        raise ValueError("invalid test credential")
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    listener.setblocking(False)
    port = listener.getsockname()[1]
    os.environ["AGENT_SERVER_URL"] = f"http://127.0.0.1:{port}"
    os.environ["AGENT_SERVER_RUNTIME_TOKEN"] = token
    os.environ["AGENT_SERVER_UI_TOKEN"] = uuid.uuid4().hex
    from app.control_api.plugin_runtime import routes

    server = uvicorn.Server(
        uvicorn.Config(
            Starlette(routes=routes),
            access_log=False,
            log_level="critical",
            timeout_graceful_shutdown=1,
        )
    )
    serving = asyncio.create_task(server.serve(sockets=[listener]))
    try:
        async with asyncio.timeout(10):
            while not server.started:
                if serving.done():
                    await serving
                    raise RuntimeError("test server startup failed")
                await asyncio.sleep(0.01)
        print(json.dumps({"port": port}), flush=True)
        await asyncio.to_thread(sys.stdin.buffer.read, 1)
    finally:
        server.should_exit = True
        try:
            async with asyncio.timeout(5):
                await serving
        finally:
            listener.close()


if __name__ == "__main__":
    asyncio.run(main())
