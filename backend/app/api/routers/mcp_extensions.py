from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.mcp_extensions.service import McpExtensionService, mcp_extension_service

router = APIRouter(prefix="/api/mcp/extensions", tags=["mcp-extensions"])


class ThreadSettingsRequest(BaseModel):
    enabled_connectors: list[str] = Field(default_factory=list)
    enabled_tools: dict[str, list[str]] = Field(default_factory=dict)
    disabled_tools: dict[str, list[str]] = Field(default_factory=dict)


def _service() -> McpExtensionService:
    return mcp_extension_service()


@router.get("/connectors")
def list_connectors() -> dict[str, Any]:
    service = _service()
    return {
        "catalog_revision": service.catalog_revision(),
        "items": service.list_connectors(),
    }


@router.get("/connectors/{connector_id}/capabilities")
def connector_capabilities(connector_id: str) -> dict[str, Any]:
    try:
        return _service().capabilities(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Connector not found.") from exc


@router.get("/threads/{thread_id}")
def get_thread_settings(thread_id: str) -> dict[str, Any]:
    service = _service()
    settings = service.thread_settings(thread_id)
    return {
        "catalog_revision": service.catalog_revision(),
        "thread_id": settings.thread_id,
        "enabled_connectors": settings.enabled_connectors,
        "enabled_tools": settings.enabled_tools,
        "disabled_tools": settings.disabled_tools,
        "updated_at": settings.updated_at,
    }


@router.put("/threads/{thread_id}")
def put_thread_settings(thread_id: str, request: ThreadSettingsRequest) -> dict[str, Any]:
    service = _service()
    try:
        settings = service.save_thread_settings(
            thread_id=thread_id,
            enabled_connectors=request.enabled_connectors,
            enabled_tools=request.enabled_tools,
            disabled_tools=request.disabled_tools,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "catalog_revision": service.catalog_revision(),
        "thread_id": settings.thread_id,
        "enabled_connectors": settings.enabled_connectors,
        "enabled_tools": settings.enabled_tools,
        "disabled_tools": settings.disabled_tools,
        "updated_at": settings.updated_at,
    }
