from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from app.security.api_key_auth import AuthContext, require_api_key
from app.security.role_guard import RoleContext, UserRole, resolve_role_context
from app.state.run_state_store import ModelConfigRecord, PromptVersionRecord, RUN_STATE_STORE
from app.telemetry.audit import AUDIT_LOGGER

router = APIRouter(prefix="/v1/admin", tags=["admin"])


class CreateModelConfigRequest(BaseModel):
    name: str = Field(min_length=1)
    provider: str = Field(min_length=1)
    model_name: str = Field(min_length=1)
    timeout_seconds: int = Field(gt=0)
    status: str = Field(default="enabled")

    @field_validator("status")
    @classmethod
    def _valid_status(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"enabled", "disabled"}:
            raise ValueError("status 必须为 enabled 或 disabled")
        return normalized


class UpdateModelConfigRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    provider: str | None = Field(default=None, min_length=1)
    model_name: str | None = Field(default=None, min_length=1)
    timeout_seconds: int | None = Field(default=None, gt=0)
    status: str | None = None

    @field_validator("status")
    @classmethod
    def _valid_status(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().lower()
        if normalized not in {"enabled", "disabled"}:
            raise ValueError("status 必须为 enabled 或 disabled")
        return normalized


class CreatePromptVersionRequest(BaseModel):
    prompt_key: str = Field(min_length=1)
    content: str = Field(min_length=1)
    note: str = ""


class PublishPromptVersionRequest(BaseModel):
    version: int = Field(ge=1)


class RollbackPromptVersionRequest(BaseModel):
    target_version: int = Field(ge=1)
    reason: str = Field(default="")


@router.get("/audits")
async def query_audits(
    actor_id: str | None = Query(default=None),
    target_type: str | None = Query(default=None),
    action: str | None = Query(default=None),
    result: str | None = Query(default=None),
    trace_id: str | None = Query(default=None),
    run_id: str | None = Query(default=None),
    thread_id: str | None = Query(default=None),
    tool_name: str | None = Query(default=None),
    start_at: str | None = Query(default=None),
    end_at: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> dict[str, Any]:
    _ensure_admin_role(role_context)
    del ctx

    items = AUDIT_LOGGER.query(
        actor_id=actor_id,
        target_type=target_type,
        action=action,
        result=result,
        trace_id=trace_id,
        run_id=run_id,
        thread_id=thread_id,
        tool_name=tool_name,
        start_at=start_at,
        end_at=end_at,
        limit=limit,
    )
    return {
        "items": items,
        "filters": {
            "actor_id": actor_id,
            "target_type": target_type,
            "action": action,
            "result": result,
            "trace_id": trace_id,
            "run_id": run_id,
            "thread_id": thread_id,
            "tool_name": tool_name,
            "start_at": start_at,
            "end_at": end_at,
            "limit": limit,
        },
    }


def _ensure_admin_role(role_context: RoleContext) -> None:
    if role_context.role != UserRole.admin:
        raise HTTPException(status_code=403, detail={"code": "FORBIDDEN_SCOPE", "message": "仅 admin 角色可访问"})


def _audit_model_config(*, actor_id: str, action: str, target_id: str, details: dict[str, Any]) -> None:
    AUDIT_LOGGER.write(
        actor_id=actor_id,
        actor_role="admin",
        action=action,
        target_type="model_config",
        target_id=target_id,
        result="success",
        trace_id=uuid.uuid4().hex,
        details=details,
    )


def _audit_prompt_version(*, actor_id: str, action: str, target_id: str, details: dict[str, Any]) -> None:
    AUDIT_LOGGER.write(
        actor_id=actor_id,
        actor_role="admin",
        action=action,
        target_type="prompt_version",
        target_id=target_id,
        result="success",
        trace_id=uuid.uuid4().hex,
        details=details,
    )


@router.get("/model-configs")
async def list_model_configs(
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> dict[str, Any]:
    _ensure_admin_role(role_context)
    del ctx

    items = await RUN_STATE_STORE.list_model_configs()
    return {"items": [item.model_dump() for item in items]}


@router.post("/model-configs")
async def create_model_config(
    payload: CreateModelConfigRequest,
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> JSONResponse:
    _ensure_admin_role(role_context)

    record = await RUN_STATE_STORE.upsert_model_config(
        ModelConfigRecord(
            model_config_id=f"mc_{uuid.uuid4().hex[:12]}",
            name=payload.name.strip(),
            provider=payload.provider.strip(),
            model_name=payload.model_name.strip(),
            timeout_seconds=payload.timeout_seconds,
            status=payload.status,
            created_by=ctx.user_id,
            updated_by=ctx.user_id,
        )
    )

    _audit_model_config(
        actor_id=ctx.user_id,
        action="model_config.create",
        target_id=record.model_config_id,
        details={"provider": record.provider, "model_name": record.model_name, "status": record.status},
    )
    return JSONResponse(status_code=201, content=record.model_dump())


@router.patch("/model-configs/{model_config_id}")
async def update_model_config(
    model_config_id: str,
    payload: UpdateModelConfigRequest,
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> dict[str, Any]:
    _ensure_admin_role(role_context)

    current = await RUN_STATE_STORE.get_model_config(model_config_id=model_config_id)
    if current is None:
        raise HTTPException(status_code=404, detail={"code": "MODEL_CONFIG_NOT_FOUND", "message": "模型配置不存在"})

    updated = current.model_copy()
    if payload.name is not None:
        updated.name = payload.name.strip()
    if payload.provider is not None:
        updated.provider = payload.provider.strip()
    if payload.model_name is not None:
        updated.model_name = payload.model_name.strip()
    if payload.timeout_seconds is not None:
        updated.timeout_seconds = payload.timeout_seconds
    if payload.status is not None:
        updated.status = payload.status
    updated.updated_by = ctx.user_id

    saved = await RUN_STATE_STORE.upsert_model_config(updated)
    _audit_model_config(
        actor_id=ctx.user_id,
        action="model_config.update",
        target_id=saved.model_config_id,
        details=payload.model_dump(exclude_none=True),
    )
    return saved.model_dump()


@router.post("/model-configs/{model_config_id}/enable")
async def enable_model_config(
    model_config_id: str,
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> dict[str, Any]:
    _ensure_admin_role(role_context)

    updated = await RUN_STATE_STORE.set_model_config_status(
        model_config_id=model_config_id,
        status="enabled",
        actor_id=ctx.user_id,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail={"code": "MODEL_CONFIG_NOT_FOUND", "message": "模型配置不存在"})

    _audit_model_config(
        actor_id=ctx.user_id,
        action="model_config.enable",
        target_id=model_config_id,
        details={"status": "enabled"},
    )
    return updated.model_dump()


@router.post("/model-configs/{model_config_id}/disable")
async def disable_model_config(
    model_config_id: str,
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> dict[str, Any]:
    _ensure_admin_role(role_context)

    updated = await RUN_STATE_STORE.set_model_config_status(
        model_config_id=model_config_id,
        status="disabled",
        actor_id=ctx.user_id,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail={"code": "MODEL_CONFIG_NOT_FOUND", "message": "模型配置不存在"})

    _audit_model_config(
        actor_id=ctx.user_id,
        action="model_config.disable",
        target_id=model_config_id,
        details={"status": "disabled"},
    )
    return updated.model_dump()


@router.post("/prompt-versions")
async def create_prompt_version(
    payload: CreatePromptVersionRequest,
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> JSONResponse:
    _ensure_admin_role(role_context)

    record = await RUN_STATE_STORE.create_prompt_version(
        prompt_key=payload.prompt_key.strip(),
        content=payload.content,
        created_by=ctx.user_id,
        prompt_version_id=f"pv_{uuid.uuid4().hex[:12]}",
        note=payload.note,
    )
    _audit_prompt_version(
        actor_id=ctx.user_id,
        action="prompt_version.create",
        target_id=record.prompt_version_id,
        details={"prompt_key": record.prompt_key, "version": record.version},
    )
    return JSONResponse(status_code=201, content=record.model_dump())


@router.get("/prompt-versions/{prompt_key}")
async def list_prompt_versions(
    prompt_key: str,
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> dict[str, Any]:
    _ensure_admin_role(role_context)
    del ctx

    items = await RUN_STATE_STORE.list_prompt_versions(prompt_key=prompt_key)
    return {"prompt_key": prompt_key, "items": [item.model_dump() for item in items]}


@router.get("/prompt-versions/{prompt_key}/active")
async def get_active_prompt_version(
    prompt_key: str,
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> dict[str, Any]:
    _ensure_admin_role(role_context)
    del ctx

    active = await RUN_STATE_STORE.get_active_prompt_version(prompt_key=prompt_key)
    if active is None:
        raise HTTPException(status_code=404, detail={"code": "PROMPT_VERSION_NOT_FOUND", "message": "暂无生效版本"})
    return active.model_dump()


@router.post("/prompt-versions/{prompt_key}/publish")
async def publish_prompt_version(
    prompt_key: str,
    payload: PublishPromptVersionRequest,
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> dict[str, Any]:
    _ensure_admin_role(role_context)

    published = await RUN_STATE_STORE.publish_prompt_version(prompt_key=prompt_key, version=payload.version)
    if published is None:
        raise HTTPException(status_code=404, detail={"code": "PROMPT_VERSION_NOT_FOUND", "message": "目标版本不存在"})

    _audit_prompt_version(
        actor_id=ctx.user_id,
        action="prompt_version.publish",
        target_id=published.prompt_version_id,
        details={"prompt_key": prompt_key, "version": payload.version},
    )
    return published.model_dump()


@router.post("/prompt-versions/{prompt_key}/rollback")
async def rollback_prompt_version(
    prompt_key: str,
    payload: RollbackPromptVersionRequest,
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> dict[str, Any]:
    _ensure_admin_role(role_context)

    rolled = await RUN_STATE_STORE.rollback_prompt_version(
        prompt_key=prompt_key,
        target_version=payload.target_version,
    )
    if rolled is None:
        raise HTTPException(status_code=404, detail={"code": "PROMPT_VERSION_NOT_FOUND", "message": "目标版本不存在"})

    _audit_prompt_version(
        actor_id=ctx.user_id,
        action="prompt_version.rollback",
        target_id=rolled.prompt_version_id,
        details={"prompt_key": prompt_key, "target_version": payload.target_version, "reason": payload.reason},
    )
    return rolled.model_dump()
