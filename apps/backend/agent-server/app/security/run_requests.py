from __future__ import annotations

import json
import re

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.agent.run_config import normalize_run_config


_THREAD_RUN = re.compile(r"/threads/[^/]+/(?:runs(?:/(?:wait|stream))?|commands)")


class RunRequestMiddleware:
    """Normalize accepted thread-run bodies before the official server stores them.

    Auth still owns thread/version admission. This layer neither creates routes
    nor grants access to stateless runs, batch runs or protocol commands.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (scope["type"] != "http" or scope["method"] != "POST"
                or not _THREAD_RUN.fullmatch(scope["path"])):
            await self.app(scope, receive, send)
            return
        chunks = []
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunks.append(message.get("body", b""))
            if not message.get("more_body", False):
                break
        raw = b"".join(chunks)
        try:
            body = json.loads(raw)
            if not isinstance(body, dict):
                raise ValueError("INVALID_RUN_CONFIG")
            run = body
            if scope["path"].endswith("/commands"):
                run = body.get("params") if body.get("method") == "run.start" else None
            if run is not None:
                if not isinstance(run, dict):
                    raise ValueError("INVALID_RUN_CONFIG")
                run["config"] = normalize_run_config(run.get("config"))
            raw = json.dumps(body, separators=(",", ":")).encode("utf-8")
        except (ValueError, TypeError):
            await JSONResponse({"error": {"category": "INVALID_RUN_CONFIG"}},
                               status_code=422)(scope, receive, send)
            return
        scope = {**scope, "headers": [
            (key, value) for key, value in scope["headers"]
            if key.lower() != b"content-length"
        ] + [(b"content-length", str(len(raw)).encode("ascii"))]}
        consumed = False

        async def receive_body():
            nonlocal consumed
            if consumed:
                return await receive()
            consumed = True
            return {"type": "http.request", "body": raw, "more_body": False}

        await self.app(scope, receive_body, send)
