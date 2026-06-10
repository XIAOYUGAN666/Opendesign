from __future__ import annotations

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.mcp_runtime.models import ThreadMcpSettings
from app.mcp_runtime.service import McpRuntimeService, mcp_runtime_service

router = APIRouter(prefix="/api/threads", tags=["thread-mcp"])


class ThreadConnectorSettingsRequest(BaseModel):
    enabled: bool = False
    profile: str = "read_only"
    enabled_tools: list[str] = Field(default_factory=list)
    disabled_tools: list[str] = Field(default_factory=list)


class ThreadMcpSettingsRequest(BaseModel):
    catalog_revision: str = ""
    connectors: dict[str, ThreadConnectorSettingsRequest] = Field(default_factory=dict)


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


@router.get("/{thread_id}/mcp")
def get_thread_mcp_settings(thread_id: str) -> dict[str, Any]:
    service = mcp_runtime_service()
    return _settings_response(service, service.thread_settings(thread_id))


@router.put("/{thread_id}/mcp")
def put_thread_mcp_settings(
    thread_id: str,
    request: ThreadMcpSettingsRequest,
) -> dict[str, Any]:
    service = mcp_runtime_service()
    saved = service.save_thread_settings(
        thread_id=thread_id,
        catalog_revision=request.catalog_revision,
        connectors={
            connector_id: _model_dump(value)
            for connector_id, value in request.connectors.items()
        },
    )
    return _settings_response(service, saved)
