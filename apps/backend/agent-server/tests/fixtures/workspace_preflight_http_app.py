from __future__ import annotations

from copy import deepcopy
import asyncio
from typing import Any
from uuid import UUID, uuid4

from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
import os
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route


PUBLIC_TOKEN = "e" * 64
WORKSPACE_ID = UUID("11111111-1111-4111-8111-111111111111")
BINDING_ID = UUID("22222222-2222-4222-8222-222222222222")
FIXTURE_INTENT_ID = UUID("77777777-7777-4777-8777-777777777777")

_workspaces: dict[UUID, dict[str, Any]] = {
    WORKSPACE_ID: {
        "id": str(WORKSPACE_ID),
        "systemKey": None,
        "isListed": True,
        "name": "浏览器项目",
        "kind": "managed",
        "status": "active",
        "sortOrder": 0,
        "primaryWorkspace": {
            "id": str(BINDING_ID),
            "kind": "managed",
            "displayName": "浏览器项目",
            "displayPath": "…/browser-fixture",
            "status": "active",
            "bindingVersion": 1,
            "syncPolicyVersion": 1,
            "lastValidatedAt": None,
        },
        "createdAt": None,
        "updatedAt": None,
    }
}
_linked_intents: dict[UUID, UUID] = {}
_knowledge_released = asyncio.Event()


def _authorized(request: Request) -> bool:
    return request.headers.get("authorization") == f"Bearer {PUBLIC_TOKEN}"


def _error(category: str, status: int) -> JSONResponse:
    return JSONResponse({"error": {"category": category}}, status_code=status)


def _workspace_summary(workspace: dict[str, Any]) -> dict[str, Any]:
    return deepcopy(workspace)


async def health(request: Request) -> JSONResponse:
    if not _authorized(request):
        return _error("UNAUTHORIZED", 401)
    return JSONResponse({"ok": True})


async def list_workspaces(request: Request) -> JSONResponse:
    if not _authorized(request):
        return _error("UNAUTHORIZED", 401)
    include_archived = request.query_params.get("includeArchived") == "true"
    include_unlisted = request.query_params.get("includeUnlisted") == "true"
    values = [
        workspace
        for workspace in _workspaces.values()
        if (include_archived or workspace["status"] != "archived")
        and (include_unlisted or workspace["isListed"])
    ]
    return JSONResponse([_workspace_summary(workspace) for workspace in values])


async def create_workspace(request: Request) -> JSONResponse:
    if not _authorized(request):
        return _error("UNAUTHORIZED", 401)
    try:
        payload = await request.json()
    except ValueError:
        return _error("VALIDATION_REJECTED", 422)
    if not isinstance(payload, dict) or not isinstance(payload.get("name"), str):
        return _error("VALIDATION_REJECTED", 422)

    kind = payload.get("kind")
    if kind == "linked":
        try:
            intent_id = UUID(str(payload.get("workspaceIntentId")))
        except (TypeError, ValueError):
            return _error("VALIDATION_REJECTED", 422)
        existing_workspace_id = _linked_intents.get(intent_id)
        if existing_workspace_id is not None:
            return JSONResponse(
                {
                    "error": {
                        "category": "VALIDATION_REJECTED",
                        "details": {"existingWorkspaceId": str(existing_workspace_id)},
                    }
                },
                status_code=409,
            )
        _linked_intents[intent_id] = WORKSPACE_ID
    elif kind != "managed":
        return _error("VALIDATION_REJECTED", 422)

    workspace_id = uuid4()
    binding_id = uuid4()
    workspace = {
        "id": str(workspace_id),
        "systemKey": None,
        "isListed": True,
        "name": payload["name"].strip(),
        "kind": kind,
        "status": "active",
        "sortOrder": len(_workspaces),
        "primaryWorkspace": {
            "id": str(binding_id),
            "kind": kind,
            "displayName": payload["name"].strip(),
            "displayPath": "…/browser-fixture",
            "status": "active",
            "bindingVersion": 1,
            "syncPolicyVersion": 1,
            "lastValidatedAt": None,
        },
        "createdAt": None,
        "updatedAt": None,
    }
    _workspaces[workspace_id] = workspace
    return JSONResponse(_workspace_summary(workspace), status_code=201)


def _find_workspace(workspace_id: str) -> dict[str, Any] | None:
    try:
        return _workspaces.get(UUID(workspace_id))
    except ValueError:
        return None


async def update_workspace(request: Request) -> JSONResponse:
    if not _authorized(request):
        return _error("UNAUTHORIZED", 401)
    workspace = _find_workspace(request.path_params["workspace_id"])
    if workspace is None:
        return _error("WORKSPACE_NOT_FOUND", 404)
    try:
        payload = await request.json()
    except ValueError:
        return _error("VALIDATION_REJECTED", 422)
    if not isinstance(payload, dict):
        return _error("VALIDATION_REJECTED", 422)
    if isinstance(payload.get("name"), str):
        workspace["name"] = payload["name"].strip()
    if isinstance(payload.get("isListed"), bool):
        workspace["isListed"] = payload["isListed"]
    if payload.get("archive") is True:
        workspace["status"] = "archived"
    return JSONResponse(_workspace_summary(workspace))


async def relink_workspace(request: Request) -> JSONResponse:
    if not _authorized(request):
        return _error("UNAUTHORIZED", 401)
    workspace = _find_workspace(request.path_params["workspace_id"])
    if workspace is None:
        return _error("WORKSPACE_NOT_FOUND", 404)
    try:
        payload = await request.json()
        UUID(str(payload["workspaceIntentId"]))
    except (ValueError, KeyError, TypeError):
        return _error("VALIDATION_REJECTED", 422)
    workspace["status"] = "active"
    workspace["primaryWorkspace"]["bindingVersion"] += 1
    workspace["primaryWorkspace"]["status"] = "active"
    return JSONResponse(_workspace_summary(workspace))


async def knowledge_window(request: Request) -> JSONResponse:
    """Test driver controls a synthetic service response, never Agent state."""
    if not _authorized(request):
        return _error("UNAUTHORIZED", 401)
    if request.method == "POST":
        _knowledge_released.set()
    else:
        await _knowledge_released.wait()
        _knowledge_released.clear()
    return JSONResponse({"released": True})


app = Starlette(
    routes=[
        Route("/__fixture__/knowledge-response", knowledge_window, methods=["GET", "POST"]),
        Route("/ok", health, methods=["GET"]),
        Route("/api/v1/workspaces", list_workspaces, methods=["GET"]),
        Route("/api/v1/workspaces", create_workspace, methods=["POST"]),
        Route("/api/v1/workspaces/{workspace_id}", update_workspace, methods=["PATCH"]),
        Route(
            "/api/v1/workspaces/{workspace_id}/relink",
            relink_workspace,
            methods=["POST"],
        ),
    ]
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:3000", "http://localhost:3000", f"http://127.0.0.1:{os.environ.get('E2E_FRONTEND_PORT', '3000')}"],
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)
