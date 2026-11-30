from __future__ import annotations

import json
import os
import re
from contextvars import ContextVar
from secrets import compare_digest
from urllib.parse import parse_qsl, urlencode
from uuid import UUID

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from src.agent.runtime.run_config import normalize_run_config
from src.agent.subagents.collaboration.service import is_child_loopback

_THREAD_RUN = re.compile(r"/threads/[^/]+/(?:runs(?:/(?:wait|stream))?|commands)")
_THREAD_STATE = re.compile(r"/threads/[^/]+/state")
_THREAD_JOIN_STREAM = re.compile(r"/threads/[^/]+/runs/[^/]+/stream")
_THREAD_CANCEL = re.compile(r"/threads/([^/]+)/runs/([^/]+)/cancel")
RUN_CANCEL_CONTEXT: ContextVar[tuple[UUID, UUID] | None] = ContextVar(
    "run_cancel_request", default=None
)


class RunRequestMiddleware:
    """Normalize accepted thread-run bodies before the official server stores them.

    Auth still owns thread/version admission. This layer neither creates routes
    nor grants access to stateless runs, batch runs or protocol commands.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] == "http"
            and scope["method"] == "POST"
            and is_child_loopback(scope)
            and (scope["path"] == "/threads" or _THREAD_RUN.fullmatch(scope["path"])
                 or _THREAD_CANCEL.fullmatch(scope["path"]))
        ):
            await self.app(scope, receive, send)
            return
        # Auth may be loaded from a file by the official server. Keep the
        # request-local marker in this canonical module and defer only these
        # stateless validators to avoid an auth/request module import cycle.
        from src.interfaces.langgraph.auth import (
            validate_client_presentation_state,
            validate_public_plugin_scope,
            validate_public_stream_mode,
        )

        if (
            scope["type"] == "http"
            and scope["method"] == "POST"
            and (cancel := _THREAD_CANCEL.fullmatch(scope["path"]))
        ):
            try:
                thread, run = UUID(cancel[1]), UUID(cancel[2])
                query = parse_qsl(
                    scope.get("query_string", b"").decode("ascii"),
                    keep_blank_values=True,
                )
                params = dict(query)
                if (
                    str(thread) != cancel[1]
                    or str(run) != cancel[2]
                    or len(params) != len(query)
                    or set(params) - {"action", "wait"}
                    or params.get("action", "interrupt") != "interrupt"
                    or params.get("wait", "0") not in {"0", "1"}
                ):
                    raise ValueError
                headers = scope.get("headers", [])
                authorization = [
                    value for key, value in headers if key.lower() == b"authorization"
                ]
                token = os.environ.get("AGENT_SERVER_UI_TOKEN", "")
                if (
                    not token
                    or len(authorization) != 1
                    or not compare_digest(
                        authorization[0], ("Bearer " + token).encode()
                    )
                ):
                    raise ValueError
                body = b""
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return
                    chunk = message.get("body", b"")
                    if len(body) + len(chunk) > 4:
                        raise ValueError
                    body += chunk
                    if not message.get("more_body", False):
                        break
                if body:
                    if (
                        body != b"null"
                        or [value for key, value in headers if key.lower() == b"content-type"] != [b"application/json"]
                        or [value for key, value in headers if key.lower() == b"content-length"] != [b"4"]
                    ):
                        raise ValueError
                    # The locked Python SDK's wait=True serializer sends JSON
                    # null for this bodyless endpoint. Preserve only that exact
                    # neutral envelope and replay the original empty contract.
                    scope = {**scope, "headers": [
                        (key, value) for key, value in headers if key.lower() != b"content-length"
                    ] + [(b"content-length", b"0")]}
            except (ValueError, UnicodeDecodeError):
                await JSONResponse(
                    {"error": {"category": "FORBIDDEN"}}, status_code=403
                )(scope, receive, send)
                return
            marker = RUN_CANCEL_CONTEXT.set((thread, run))
            delivered = False

            async def empty_body():
                nonlocal delivered
                if not delivered:
                    delivered = True
                    return {"type": "http.request", "body": b"", "more_body": False}
                return await receive()

            try:
                await self.app(scope, empty_body, send)
            finally:
                RUN_CANCEL_CONTEXT.reset(marker)
            return
        if (
            scope["type"] == "http"
            and scope["method"] == "GET"
            and _THREAD_JOIN_STREAM.fullmatch(scope["path"])
        ):
            query = parse_qsl(
                scope.get("query_string", b"").decode("ascii"), keep_blank_values=True
            )
            raw_mode = next(
                (value for key, value in query if key == "stream_mode"), None
            )
            try:
                if sum(key == "stream_mode" for key, _ in query) > 1:
                    raise ValueError("INVALID_PUBLIC_STREAM_MODE")
                mode = (
                    json.loads(raw_mode)
                    if raw_mode and raw_mode.startswith("[")
                    else raw_mode
                )
                validate_public_stream_mode(mode)
            except ValueError:
                await JSONResponse(
                    {"error": {"category": "INVALID_PUBLIC_STREAM_MODE"}},
                    status_code=422,
                )(scope, receive, send)
                return
            if not raw_mode:
                query = [(key, value) for key, value in query if key != "stream_mode"]
                query.append(
                    (
                        "stream_mode",
                        json.dumps(["values", "updates", "messages-tuple", "custom"]),
                    )
                )
                scope = {**scope, "query_string": urlencode(query).encode("ascii")}
            await self.app(scope, receive, send)
            return
        if (
            scope["type"] != "http"
            or scope["method"] != "POST"
            or not (
                _THREAD_RUN.fullmatch(scope["path"])
                or _THREAD_STATE.fullmatch(scope["path"])
                or scope["path"] == "/threads"
            )
        ):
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
        marker_token = None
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
                if "supersteps" in body:
                    await JSONResponse(
                        {"error": {"category": "FORBIDDEN"}}, status_code=403
                    )(scope, receive, send)
                    return
            if _THREAD_STATE.fullmatch(scope["path"]):
                from src.interfaces.langgraph.approval_resume import (
                    END_WRITE_CONTEXT,
                    get_approval_resume_coordinator,
                )

                headers = dict(scope.get("headers", []))
                runtime_token = os.environ.get("AGENT_SERVER_RUNTIME_TOKEN", "")
                ticket = headers.get(b"x-task-end-intent", b"").decode(
                    "ascii", errors="replace"
                )
                try:
                    thread_id = UUID(scope["path"].split("/")[2])
                except ValueError:
                    thread_id = None
                if (
                    not runtime_token
                    or not compare_digest(
                        headers.get(b"authorization", b""),
                        ("Bearer " + runtime_token).encode(),
                    )
                    or thread_id is None
                    or not ticket
                    or not await get_approval_resume_coordinator().consume_end_write(
                        ticket, thread_id, body
                    )
                ):
                    await JSONResponse(
                        {"error": {"category": "FORBIDDEN"}}, status_code=403
                    )(scope, receive, send)
                    return
                marker_token = END_WRITE_CONTEXT.set(thread_id)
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

        try:
            await self.app(scope, receive_body, send)
        finally:
            if marker_token is not None:
                END_WRITE_CONTEXT.reset(marker_token)
