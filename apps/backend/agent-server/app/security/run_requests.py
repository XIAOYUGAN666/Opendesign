from __future__ import annotations

import json
import re
from urllib.parse import parse_qsl, urlencode

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.agent.run_config import normalize_run_config
from app.security.auth import validate_client_presentation_state, validate_public_stream_mode, validate_public_plugin_scope


_THREAD_RUN = re.compile(r"/threads/[^/]+/(?:runs(?:/(?:wait|stream))?|commands)")
_THREAD_STATE = re.compile(r"/threads/[^/]+/state")
_THREAD_JOIN_STREAM = re.compile(r"/threads/[^/]+/runs/[^/]+/stream")


class RunRequestMiddleware:
    """Normalize accepted thread-run bodies before the official server stores them.

    Auth still owns thread/version admission. This layer neither creates routes
    nor grants access to stateless runs, batch runs or protocol commands.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] == "GET" and _THREAD_JOIN_STREAM.fullmatch(scope["path"]):
            query = parse_qsl(scope.get("query_string", b"").decode("ascii"), keep_blank_values=True)
            raw_mode = next((value for key, value in query if key == "stream_mode"), None)
            try:
                if sum(key == "stream_mode" for key, _ in query) > 1:
                    raise ValueError("INVALID_PUBLIC_STREAM_MODE")
                mode = json.loads(raw_mode) if raw_mode and raw_mode.startswith("[") else raw_mode
                validate_public_stream_mode(mode)
            except ValueError:
                await JSONResponse({"error": {"category": "INVALID_PUBLIC_STREAM_MODE"}}, status_code=422)(scope, receive, send)
                return
            if not raw_mode:
                query = [(key, value) for key, value in query if key != "stream_mode"]
                query.append(("stream_mode", json.dumps(["values", "updates", "messages-tuple", "custom"])))
                scope = {**scope, "query_string": urlencode(query).encode("ascii")}
            await self.app(scope, receive, send)
            return
        if (scope["type"] != "http" or scope["method"] != "POST"
                or not (_THREAD_RUN.fullmatch(scope["path"]) or _THREAD_STATE.fullmatch(scope["path"]) or scope["path"] == "/threads")):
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
            validate_public_plugin_scope(body)
            if _THREAD_STATE.fullmatch(scope["path"]):
                validate_client_presentation_state(body.get("values"))
            if scope["path"] == "/threads":
                def validate_supersteps(value):
                    if isinstance(value, dict):
                        if "values" in value:
                            validate_client_presentation_state(value["values"])
                        for nested in value.values():
                            validate_supersteps(nested)
                    elif isinstance(value, list):
                        for nested in value:
                            validate_supersteps(nested)
                validate_supersteps(body.get("supersteps"))
            run = body
            if not _THREAD_RUN.fullmatch(scope["path"]):
                run = None
            if scope["path"].endswith("/commands"):
                run = body.get("params") if body.get("method") == "run.start" else None
            if run is not None:
                if not isinstance(run, dict):
                    raise ValueError("INVALID_RUN_CONFIG")
                validate_client_presentation_state(run.get("input"))
                command = run.get("command")
                if isinstance(command, dict):
                    validate_client_presentation_state(command.get("update"))
                validate_public_stream_mode(run.get("stream_mode"))
                run["config"] = normalize_run_config(run.get("config"))
            raw = json.dumps(body, separators=(",", ":")).encode("utf-8")
        except (ValueError, TypeError) as error:
            category = str(error) if str(error) in {"SERVER_PRESENTATION_STATE_FORBIDDEN", "INVALID_PUBLIC_STREAM_MODE", "SERVER_PLUGIN_SCOPE_FORBIDDEN"} else "INVALID_RUN_CONFIG"
            await JSONResponse({"error": {"category": category}},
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
