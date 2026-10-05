from __future__ import annotations

import asyncio
import os

from langgraph_sdk import get_client
from phase0_admission import admission
from phase0_security import BoundaryMiddleware
from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route


PROFILE_NAMESPACE = ("application", "permission-profile")
PROFILE_KEY = "current"
PROFILES = {"ask_user", "auto_review", "full_access"}
write_lock = asyncio.Lock()


def sdk_headers(_: Request) -> dict[str, str]:
    return {"authorization": "Bearer " + os.environ["PHASE0_INTERNAL_TOKEN"]}


async def put_profile(request: Request) -> JSONResponse:
    try:
        payload = await request.json()
    except ValueError:
        return JSONResponse({"error": "invalid_request"}, status_code=400)
    if not isinstance(payload, dict):
        return JSONResponse({"error": "invalid_request"}, status_code=400)
    profile = payload.get("profile")
    expected_revision = payload.get("expected_revision")
    if (
        not isinstance(profile, str)
        or profile not in PROFILES
        or type(expected_revision) is not int
        or expected_revision < 0
        or set(payload) != {"profile", "expected_revision"}
    ):
        return JSONResponse({"error": "invalid_request"}, status_code=400)

    async with write_lock:
        async with get_client(
            url=os.environ["PHASE0_AGENT_SERVER_URL"], headers=sdk_headers(request)
        ) as client:
            current = await client.store.get_item(PROFILE_NAMESPACE, PROFILE_KEY)
            revision = current["value"]["revision"] if current else 0
            if revision != expected_revision:
                return JSONResponse({"error": "revision_conflict"}, status_code=409)
            await admission.sync_revision(revision)
            await admission.close()
            try:
                await admission.wait_for_tickets_empty()
                await admission.wait_for_cleanup_finish()
            except TimeoutError:
                return JSONResponse({"error": "recovery_required"}, status_code=503)
            if await admission.should_fail_cleanup():
                return JSONResponse({"error": "cleanup_failed"}, status_code=503)
            if await admission.should_fail_store():
                return JSONResponse({"error": "store_failed"}, status_code=503)
            record = {"profile": profile, "revision": revision + 1}
            try:
                await client.store.put_item(PROFILE_NAMESPACE, PROFILE_KEY, record)
            except Exception:
                return JSONResponse({"error": "store_failed"}, status_code=503)
        await admission.finish(cleanup_confirmed=True, store_committed=True)
    return JSONResponse(record)


async def get_profile(request: Request) -> JSONResponse:
    async with get_client(
        url=os.environ["PHASE0_AGENT_SERVER_URL"], headers=sdk_headers(request)
    ) as client:
        current = await client.store.get_item(PROFILE_NAMESPACE, PROFILE_KEY)
    record = current["value"] if current else {"profile": "ask_user", "revision": 0}
    return JSONResponse(record)


async def admission_status(_: Request) -> JSONResponse:
    return JSONResponse(await admission.status())


async def update_admission_controls(request: Request) -> JSONResponse:
    try:
        payload = await request.json()
    except ValueError:
        return JSONResponse({"error": "invalid_request"}, status_code=400)
    permitted = {
        "allow_create_finish",
        "allow_cleanup_finish",
        "fail_cleanup",
        "fail_store",
    }
    if (
        not isinstance(payload, dict)
        or not payload
        or set(payload) - permitted
        or any(type(value) is not bool for value in payload.values())
    ):
        return JSONResponse({"error": "invalid_request"}, status_code=400)
    await admission.configure(**payload)
    return JSONResponse(await admission.status())


async def await_create_started(_: Request) -> JSONResponse:
    try:
        await asyncio.wait_for(admission.create_started.wait(), timeout=5)
    except TimeoutError:
        return JSONResponse({"error": "timed_out"}, status_code=504)
    return JSONResponse(await admission.status())


async def await_closed(_: Request) -> JSONResponse:
    try:
        await asyncio.wait_for(admission.closed.wait(), timeout=5)
    except TimeoutError:
        return JSONResponse({"error": "timed_out"}, status_code=504)
    return JSONResponse(await admission.status())


async def await_rejected(_: Request) -> JSONResponse:
    try:
        await asyncio.wait_for(admission.rejected.wait(), timeout=5)
    except TimeoutError:
        return JSONResponse({"error": "timed_out"}, status_code=504)
    return JSONResponse(await admission.status())


async def reconcile_admission(request: Request) -> JSONResponse:
    async with get_client(
        url=os.environ["PHASE0_AGENT_SERVER_URL"], headers=sdk_headers(request)
    ) as client:
        current = await client.store.get_item(PROFILE_NAMESPACE, PROFILE_KEY)
    revision = current["value"]["revision"] if current else 0
    try:
        await admission.reconcile(revision)
    except RuntimeError:
        return JSONResponse({"error": "recovery_required"}, status_code=503)
    return JSONResponse(await admission.status())


app = Starlette(
    routes=[
        Route(
            "/application/compatibility/permission-profile",
            put_profile,
            methods=["PUT"],
        ),
        Route(
            "/application/compatibility/permission-profile",
            get_profile,
            methods=["GET"],
        ),
        Route("/application/compatibility/admission", admission_status, methods=["GET"]),
        Route(
            "/application/compatibility/admission/controls",
            update_admission_controls,
            methods=["PUT"],
        ),
        Route(
            "/application/compatibility/admission/await-create-started",
            await_create_started,
            methods=["POST"],
        ),
        Route(
            "/application/compatibility/admission/await-closed",
            await_closed,
            methods=["POST"],
        ),
        Route(
            "/application/compatibility/admission/await-rejected",
            await_rejected,
            methods=["POST"],
        ),
        Route(
            "/application/compatibility/admission/reconcile",
            reconcile_admission,
            methods=["POST"],
        ),
    ]
)
app.add_middleware(BoundaryMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:3001"],
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)
