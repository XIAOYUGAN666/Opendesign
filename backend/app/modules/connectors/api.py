from __future__ import annotations

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.modules.connectors.models import ThreadMcpSettings
from app.modules.connectors.service import McpRuntimeService, mcp_runtime_service

router = APIRouter(tags=["mcp-connectors"])


class SecretRequest(BaseModel):
    key: str
    value: str


class ThreadConnectorSettingsRequest(BaseModel):
    enabled: bool = False
    profile: str = "read_only"
    enabled_tools: list[str] = Field(default_factory=list)
    disabled_tools: list[str] = Field(default_factory=list)


class ThreadMcpSettingsRequest(BaseModel):
    catalog_revision: str = ""
    connectors: dict[str, ThreadConnectorSettingsRequest] = Field(default_factory=dict)


class AssistantUiMcpStorageRequest(BaseModel):
    servers: list[dict[str, Any]] = Field(default_factory=list)


def _model_dump(model: BaseModel) -> dict[str, Any]:
    if hasattr(model, "model_dump"):
        return model.model_dump()
    return model.dict()


def _settings_response(
    service: McpRuntimeService,
    settings: ThreadMcpSettings,
) -> dict[str, Any]:
    response = asdict(settings)
    response["skill_injections"] = service.skill_injections(settings)
    return response


@router.get("/api/mcp/connectors")
def list_connectors() -> dict[str, Any]:
    service = mcp_runtime_service()
    return {"catalog_revision": service.catalog_revision(), "items": service.list_connectors()}


@router.get("/api/mcp/connectors/{connector_id}")
def get_connector(connector_id: str) -> dict[str, Any]:
    try:
        return mcp_runtime_service().connector_view(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/mcp/connectors/{connector_id}/secrets")
def save_secret(connector_id: str, request: SecretRequest) -> dict[str, Any]:
    try:
        return mcp_runtime_service().write_secret(connector_id, request.key, request.value)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/mcp/connectors/{connector_id}/start")
def start_connector(connector_id: str) -> dict[str, Any]:
    try:
        return mcp_runtime_service().start(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/mcp/connectors/{connector_id}/stop")
def stop_connector(connector_id: str) -> dict[str, Any]:
    try:
        return mcp_runtime_service().stop(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/mcp/connectors/{connector_id}/restart")
def restart_connector(connector_id: str) -> dict[str, Any]:
    try:
        return mcp_runtime_service().restart(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/mcp/connectors/{connector_id}/discover")
async def discover_connector(connector_id: str) -> dict[str, Any]:
    try:
        return await mcp_runtime_service().discover(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/api/mcp/connectors/{connector_id}/capabilities")
def connector_capabilities(connector_id: str) -> dict[str, Any]:
    try:
        return mcp_runtime_service().capabilities(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/api/mcp/connectors/{connector_id}/logs")
def connector_logs(
    connector_id: str,
    lines: int = Query(default=200, ge=1, le=1000),
) -> dict[str, Any]:
    try:
        return mcp_runtime_service().logs(connector_id, lines)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/api/threads/{thread_id}/mcp")
def get_thread_mcp_settings(thread_id: str) -> dict[str, Any]:
    service = mcp_runtime_service()
    return _settings_response(service, service.thread_settings(thread_id))


@router.put("/api/threads/{thread_id}/mcp")
def put_thread_mcp_settings(
    thread_id: str,
    request: ThreadMcpSettingsRequest,
) -> dict[str, Any]:
    service = mcp_runtime_service()
    saved = service.save_thread_settings(
        thread_id=thread_id,
        catalog_revision=request.catalog_revision,
        connectors={
            connector_id: _model_dump(value) for connector_id, value in request.connectors.items()
        },
    )
    return _settings_response(service, saved)


@router.get("/api/threads/{thread_id}/mcp/storage")
def get_assistant_ui_mcp_storage(thread_id: str) -> dict[str, Any]:
    return mcp_runtime_service().load_mcp_storage(thread_id)


@router.put("/api/threads/{thread_id}/mcp/storage")
def put_assistant_ui_mcp_storage(
    thread_id: str,
    request: AssistantUiMcpStorageRequest,
) -> dict[str, Any]:
    return mcp_runtime_service().save_mcp_storage(
        thread_id=thread_id,
        servers=request.servers,
    )
