from __future__ import annotations

from copy import deepcopy
from typing import Any
from uuid import UUID, uuid4

from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
import os
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route


PUBLIC_TOKEN = "e" * 64
PROJECT_ID = UUID("11111111-1111-4111-8111-111111111111")
WORKSPACE_ID = UUID("22222222-2222-4222-8222-222222222222")
FIXTURE_INTENT_ID = UUID("77777777-7777-4777-8777-777777777777")

_projects: dict[UUID, dict[str, Any]] = {
    PROJECT_ID: {
        "id": str(PROJECT_ID),
        "systemKey": None,
        "name": "浏览器项目",
        "kind": "managed",
        "status": "active",
        "sortOrder": 0,
        "primaryWorkspace": {
            "id": str(WORKSPACE_ID),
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


def _authorized(request: Request) -> bool:
    return request.headers.get("authorization") == f"Bearer {PUBLIC_TOKEN}"


def _error(category: str, status: int) -> JSONResponse:
    return JSONResponse({"error": {"category": category}}, status_code=status)


def _project_summary(project: dict[str, Any]) -> dict[str, Any]:
    return deepcopy(project)


async def health(request: Request) -> JSONResponse:
    if not _authorized(request):
        return _error("UNAUTHORIZED", 401)
    return JSONResponse({"ok": True})


async def list_projects(request: Request) -> JSONResponse:
    if not _authorized(request):
        return _error("UNAUTHORIZED", 401)
    include_archived = request.query_params.get("includeArchived") == "true"
    values = [
        project
        for project in _projects.values()
        if include_archived or project["status"] != "archived"
    ]
    return JSONResponse([_project_summary(project) for project in values])


async def create_project(request: Request) -> JSONResponse:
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
        existing_project_id = _linked_intents.get(intent_id)
        if existing_project_id is not None:
            return JSONResponse(
                {
                    "error": {
                        "category": "VALIDATION_REJECTED",
                        "details": {"existingProjectId": str(existing_project_id)},
                    }
                },
                status_code=409,
            )
        _linked_intents[intent_id] = PROJECT_ID
    elif kind != "managed":
        return _error("VALIDATION_REJECTED", 422)

    project_id = uuid4()
    workspace_id = uuid4()
    project = {
        "id": str(project_id),
        "systemKey": None,
        "name": payload["name"].strip(),
        "kind": kind,
        "status": "active",
        "sortOrder": len(_projects),
        "primaryWorkspace": {
            "id": str(workspace_id),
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
    _projects[project_id] = project
    return JSONResponse(_project_summary(project), status_code=201)


def _find_project(project_id: str) -> dict[str, Any] | None:
    try:
        return _projects.get(UUID(project_id))
    except ValueError:
        return None


async def update_project(request: Request) -> JSONResponse:
    if not _authorized(request):
        return _error("UNAUTHORIZED", 401)
    project = _find_project(request.path_params["project_id"])
    if project is None:
        return _error("PROJECT_NOT_FOUND", 404)
    try:
        payload = await request.json()
    except ValueError:
        return _error("VALIDATION_REJECTED", 422)
    if not isinstance(payload, dict):
        return _error("VALIDATION_REJECTED", 422)
    if isinstance(payload.get("name"), str):
        project["name"] = payload["name"].strip()
        project["primaryWorkspace"]["displayName"] = project["name"]
    if payload.get("archive") is True:
        project["status"] = "archived"
    return JSONResponse(_project_summary(project))


async def relink_project(request: Request) -> JSONResponse:
    if not _authorized(request):
        return _error("UNAUTHORIZED", 401)
    project = _find_project(request.path_params["project_id"])
    if project is None:
        return _error("PROJECT_NOT_FOUND", 404)
    try:
        payload = await request.json()
        UUID(str(payload["workspaceIntentId"]))
    except (ValueError, KeyError, TypeError):
        return _error("VALIDATION_REJECTED", 422)
    project["status"] = "active"
    project["primaryWorkspace"]["bindingVersion"] += 1
    project["primaryWorkspace"]["status"] = "active"
    return JSONResponse(_project_summary(project))


app = Starlette(
    routes=[
        Route("/ok", health, methods=["GET"]),
        Route("/api/v1/projects", list_projects, methods=["GET"]),
        Route("/api/v1/projects", create_project, methods=["POST"]),
        Route("/api/v1/projects/{project_id}", update_project, methods=["PATCH"]),
        Route(
            "/api/v1/projects/{project_id}/relink",
            relink_project,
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
