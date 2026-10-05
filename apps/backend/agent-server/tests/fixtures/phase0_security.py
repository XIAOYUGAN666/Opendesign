from __future__ import annotations

import asyncio
import os
import re
import secrets

from langgraph_sdk import get_client
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


_grant_resume_locks: dict[str, asyncio.Lock] = {}
_claimed_grant_resumes: set[tuple[str, str]] = set()
_approval_compatibility_threads: set[str] = set()


def _is_approval_response(value: object, interrupt_id: str | None = None) -> bool:
    return (
        isinstance(value, dict)
        and set(value) == {"interrupt_id", "decisions"}
        and isinstance(value.get("interrupt_id"), str)
        and (interrupt_id is None or value["interrupt_id"] == interrupt_id)
        and isinstance(value.get("decisions"), list)
        and len(value["decisions"]) == 1
        and all(
            isinstance(item, dict)
            and set(item) == {"tool_call_id", "option_id"}
            and isinstance(item["tool_call_id"], str)
            and item["option_id"] in {"deny", "once", "thread"}
            for item in value["decisions"]
        )
    )


def _is_approval_start(params: object, thread_id: str) -> bool:
    if not isinstance(params, dict) or set(params) != {
        "input",
        "config",
        "assistant_id",
    }:
        return False
    if params.get("assistant_id") != "approval_compatibility":
        return False
    values = params.get("input")
    if (
        not isinstance(values, dict)
        or set(values) - {"messages", "mode", "probe"}
        or values.get("mode") not in {"single", "parallel"}
        or not isinstance(values.get("messages"), list)
    ):
        return False
    config = params.get("config")
    return (
        isinstance(config, dict)
        and set(config) == {"configurable"}
        and isinstance(config.get("configurable"), dict)
        and config["configurable"] == {"thread_id": thread_id}
    )


def _is_approval_resume(params: object) -> bool:
    if not isinstance(params, dict):
        return False
    if set(params) == {"namespace", "interrupt_id", "response"}:
        interrupt_id = params.get("interrupt_id")
        return (
            isinstance(interrupt_id, str)
            and params.get("namespace") == []
            and _is_approval_response(params.get("response"), interrupt_id)
        )
    if set(params) != {"responses"}:
        return False
    responses = params.get("responses")
    if not isinstance(responses, list) or len(responses) != 2:
        return False
    interrupt_ids: set[str] = set()
    for item in responses:
        if not isinstance(item, dict) or set(item) != {
            "namespace",
            "interrupt_id",
            "response",
        }:
            return False
        interrupt_id = item.get("interrupt_id")
        if (
            not isinstance(interrupt_id, str)
            or interrupt_id in interrupt_ids
            or item.get("namespace") != []
            or not _is_approval_response(item.get("response"), interrupt_id)
        ):
            return False
        interrupt_ids.add(interrupt_id)
    return True


def _is_history_read(payload: object) -> bool:
    return (
        isinstance(payload, dict)
        and set(payload) == {"limit"}
        and type(payload.get("limit")) is int
        and 0 < payload["limit"] <= 20
    )


def _is_event_subscription(payload: object) -> bool:
    if not isinstance(payload, dict) or set(payload) - {
        "channels",
        "namespaces",
        "depth",
        "since",
    }:
        return False
    channels = payload.get("channels")
    if (
        not isinstance(channels, list)
        or not channels
        or len(channels) > 20
        or any(not isinstance(channel, str) for channel in channels)
    ):
        return False
    if "namespaces" in payload and (
        not isinstance(payload["namespaces"], list)
        or any(
            not isinstance(namespace, list)
            or any(not isinstance(segment, str) for segment in namespace)
            for namespace in payload["namespaces"]
        )
    ):
        return False
    if "depth" in payload and (
        type(payload["depth"]) is not int or payload["depth"] < 0
    ):
        return False
    return "since" not in payload or (
        type(payload["since"]) is int and payload["since"] >= 0
    )


async def _pending_interrupt_ids(thread_id: str) -> set[str]:
    async with get_client(
        url=os.environ["PHASE0_AGENT_SERVER_URL"],
        headers={"authorization": "Bearer " + os.environ["PHASE0_INTERNAL_TOKEN"]},
    ) as client:
        state = await client.threads.get_state(thread_id)
    return {
        str(interrupt["id"])
        for task in state.get("tasks", [])
        for interrupt in task.get("interrupts", [])
        if isinstance(interrupt, dict) and isinstance(interrupt.get("id"), str)
    }


class BoundaryMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        host = request.url.hostname
        if host not in {"127.0.0.1", "localhost"}:
            return JSONResponse({"error": "invalid_host"}, status_code=400)
        if request.url.path == "/ok" and request.method == "GET":
            return await call_next(request)
        origin = request.headers.get("origin")
        if origin is not None and origin != "http://127.0.0.1:3001":
            return JSONResponse({"error": "forbidden_origin"}, status_code=403)
        if request.method == "OPTIONS":
            wanted_method = request.headers.get("access-control-request-method", "")
            wanted_headers = {
                item.strip().lower()
                for item in request.headers.get(
                    "access-control-request-headers", ""
                ).split(",")
                if item.strip()
            }
            if (
                origin != "http://127.0.0.1:3001"
                or wanted_method not in {"GET", "POST"}
                or wanted_headers - {"authorization", "content-type"}
            ):
                return JSONResponse({"error": "forbidden_preflight"}, status_code=403)
            return Response(
                status_code=204,
                headers={
                    "Access-Control-Allow-Origin": origin,
                    "Access-Control-Allow-Methods": "GET, POST",
                    "Access-Control-Allow-Headers": "Authorization, Content-Type",
                    "Vary": "Origin",
                },
            )
        supplied = request.headers.get("authorization", "")
        role = next(
            (
                name
                for name in ("internal", "ui", "control")
                if secrets.compare_digest(
                    supplied,
                    "Bearer " + os.environ[f"PHASE0_{name.upper()}_TOKEN"],
                )
            ),
            None,
        )
        if role is None:
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        if role == "internal":
            return await call_next(request)
        path, method = request.url.path, request.method
        compatibility_methods = {
            "/application/compatibility/permission-profile": {"GET", "PUT"},
            "/application/compatibility/admission": {"GET"},
            "/application/compatibility/admission/controls": {"PUT"},
            "/application/compatibility/admission/await-create-started": {"POST"},
            "/application/compatibility/admission/await-closed": {"POST"},
            "/application/compatibility/admission/await-rejected": {"POST"},
            "/application/compatibility/admission/reconcile": {"POST"},
        }
        if path in compatibility_methods:
            if role != "control" or method not in compatibility_methods[path]:
                return JSONResponse({"error": "forbidden"}, status_code=403)
            return await call_next(request)
        if role != "ui":
            return JSONResponse({"error": "forbidden"}, status_code=403)
        thread_match = re.fullmatch(r"/threads/([^/]+)", path)
        state_match = re.fullmatch(r"/threads/([^/]+)/state", path)
        if method == "GET" and (thread_match is not None or state_match is not None):
            return await call_next(request)
        is_create = path == "/threads" and method == "POST"
        run_match = re.fullmatch(r"/threads/([^/]+)/runs(?:/wait|/stream)?", path)
        history_match = re.fullmatch(r"/threads/([^/]+)/history", path)
        commands_match = re.fullmatch(r"/threads/([^/]+)/commands", path)
        events_match = re.fullmatch(r"/threads/([^/]+)/stream/events", path)
        is_legacy_run = method == "POST" and run_match is not None
        is_protocol_read = method == "POST" and (
            history_match is not None or events_match is not None
        )
        is_protocol_command = method == "POST" and commands_match is not None
        if not (is_create or is_legacy_run or is_protocol_read or is_protocol_command):
            return JSONResponse({"error": "forbidden"}, status_code=403)
        try:
            content_length = int(request.headers.get("content-length", "0"))
        except ValueError:
            return JSONResponse({"error": "invalid_length"}, status_code=400)
        if content_length < 0:
            return JSONResponse({"error": "invalid_length"}, status_code=400)
        if content_length > 65536:
            return JSONResponse({"error": "too_large"}, status_code=413)
        raw = await request.body()
        if len(raw) > 65536:
            return JSONResponse({"error": "too_large"}, status_code=413)
        try:
            body = await request.json()
        except ValueError:
            return JSONResponse({"error": "invalid_request"}, status_code=400)
        if not isinstance(body, dict):
            return JSONResponse({"error": "invalid_request"}, status_code=400)
        if is_create:
            allowed = {"thread_id", "metadata", "graph_id", "if_exists"}
            if set(body) - allowed:
                return JSONResponse({"error": "forbidden"}, status_code=403)
            return await call_next(request)
        if history_match is not None:
            if not _is_history_read(body):
                return JSONResponse({"error": "forbidden"}, status_code=403)
            return await call_next(request)
        if events_match is not None:
            if (
                events_match.group(1) not in _approval_compatibility_threads
                or not _is_event_subscription(body)
            ):
                return JSONResponse({"error": "forbidden"}, status_code=403)
            return await call_next(request)
        if commands_match is not None:
            thread_id = commands_match.group(1)
            if (
                not isinstance(body.get("id"), int)
                or set(body) != {"id", "method", "params"}
            ):
                return JSONResponse({"error": "forbidden"}, status_code=403)
            if body["method"] == "run.start" and _is_approval_start(
                body.get("params"), thread_id
            ):
                _approval_compatibility_threads.add(thread_id)
                return await call_next(request)
            if (
                body["method"] == "input.respond"
                and thread_id in _approval_compatibility_threads
                and _is_approval_resume(body.get("params"))
            ):
                return await call_next(request)
            return JSONResponse({"error": "forbidden"}, status_code=403)
        if any(
            body.get(key) is not None
            for key in (
                "checkpoint",
                "checkpoint_id",
                "interrupt_before",
                "interrupt_after",
            )
        ):
            return JSONResponse({"error": "forbidden"}, status_code=403)
        if body.get("context") or body.get("config"):
            return JSONResponse({"error": "forbidden"}, status_code=403)
        values = {} if body.get("input") is None else body.get("input")
        command = {} if body.get("command") is None else body.get("command")
        if (
            not isinstance(values, dict)
            or not isinstance(command, dict)
            or set(values) - {"messages", "mode", "probe"}
            or set(command) - {"resume"}
        ):
            return JSONResponse({"error": "forbidden"}, status_code=403)
        if body.get("assistant_id") == "phase0_grant" and command:
            resume = command.get("resume")
            if (
                not isinstance(resume, dict)
                or set(resume) != {"interrupt_id", "option_id"}
                or not isinstance(resume["interrupt_id"], str)
                or resume["option_id"] not in {"deny", "once", "thread"}
            ):
                return JSONResponse({"error": "forbidden"}, status_code=403)
            assert run_match is not None
            thread_id = run_match.group(1)
            lock = _grant_resume_locks.setdefault(thread_id, asyncio.Lock())
            async with lock:
                identity = (thread_id, resume["interrupt_id"])
                if (
                    identity in _claimed_grant_resumes
                    or resume["interrupt_id"]
                    not in await _pending_interrupt_ids(thread_id)
                ):
                    return JSONResponse(
                        {"error": "stale_interrupt"}, status_code=409
                    )
                _claimed_grant_resumes.add(identity)
                try:
                    return await call_next(request)
                except BaseException:
                    _claimed_grant_resumes.discard(identity)
                    raise
        return await call_next(request)
