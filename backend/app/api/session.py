from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.runtime.config import SETTINGS
from app.runtime.orchestrator import CHAT_ORCHESTRATOR, ChatRunRequest
from app.runtime.retry_policy import is_retryable
from app.security.api_key_auth import AuthContext, require_api_key
from app.security.role_guard import RoleContext, UserRole, resolve_role_context
from app.state.run_state_store import RUN_STATE_STORE

router = APIRouter(prefix="/v1/chat", tags=["chat-session"])


class RetryRunRequest(BaseModel):
    mode: str = Field(default="same_input")
    idempotency_key: str = Field(min_length=1)
    message: str | None = None


def _ensure_user_role(role_context: RoleContext) -> None:
    if role_context.role != UserRole.user:
        raise HTTPException(status_code=403, detail={"code": "FORBIDDEN_SCOPE", "message": "仅 user 角色可访问"})


async def _ensure_thread_owner(*, thread_id: str, user_id: str) -> None:
    thread = await RUN_STATE_STORE.get_thread(thread_id=thread_id)
    if thread is None:
        raise HTTPException(status_code=404, detail={"code": "THREAD_NOT_FOUND", "message": "会话不存在"})
    if thread.owner_user_id != user_id:
        raise HTTPException(status_code=403, detail={"code": "FORBIDDEN_SCOPE", "message": "无权访问该会话"})


@router.post("/sessions/{thread_id}/runs/{run_id}/retry")
async def retry_chat_run(
    thread_id: str,
    run_id: str,
    payload: RetryRunRequest,
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> JSONResponse:
    _ensure_user_role(role_context)
    await _ensure_thread_owner(thread_id=thread_id, user_id=ctx.user_id)

    run = await RUN_STATE_STORE.get_run(run_id=run_id)
    if run is None or run.thread_id != thread_id:
        raise HTTPException(status_code=404, detail={"code": "RUN_NOT_FOUND", "message": "运行不存在"})

    if RUN_STATE_STORE.has_retry_lock(run_id=run_id):
        raise HTTPException(status_code=409, detail={"code": "RETRY_IN_PROGRESS", "message": "任务正在重试中"})

    ok, reason = is_retryable(status=run.status, retry_count=run.retry_count, max_retries=run.max_retry)
    if not ok:
        raise HTTPException(status_code=400, detail={"code": "TASK_NOT_RETRYABLE", "message": reason})

    mode = payload.mode.strip().lower() or "same_input"
    if mode not in {"same_input", "rewrite_input"}:
        raise HTTPException(status_code=400, detail={"code": "INVALID_REQUEST", "message": "不支持的重试模式"})

    message = run.last_user_message.strip()
    if mode == "rewrite_input":
        message = (payload.message or "").strip()
        if not message:
            raise HTTPException(status_code=400, detail={"code": "INVALID_REQUEST", "message": "改写输入不能为空"})
    if not message:
        messages = await RUN_STATE_STORE.list_thread_messages(thread_id=thread_id, limit=50)
        for item in reversed(messages):
            if item.role == "user" and item.content.strip():
                message = item.content.strip()
                break
    if not message:
        raise HTTPException(status_code=400, detail={"code": "INVALID_REQUEST", "message": "无法确定重试输入"})

    if not RUN_STATE_STORE.acquire_retry_lock(run_id=run_id):
        raise HTTPException(status_code=409, detail={"code": "RETRY_IN_PROGRESS", "message": "任务正在重试中"})

    next_retry_count = run.retry_count + 1
    await RUN_STATE_STORE.upsert_run(
        run.model_copy(
            update={
                "status": "running",
                "retry_count": next_retry_count,
                "last_user_message": message,
                "last_retry_mode": mode,
                "error_code": None,
            }
        )
    )

    request = ChatRunRequest(
        thread_id=thread_id,
        run_id=run_id,
        trace_id=run.trace_id,
        user_id=ctx.user_id,
        message=message,
        mcp_servers=SETTINGS.mcp_servers,
        skip_append_user_message=True,
        is_retry=True,
        retry_mode=mode,
    )

    inline = True
    if inline:
        try:
            await CHAT_ORCHESTRATOR.run(request)
        except Exception:
            RUN_STATE_STORE.release_retry_lock(run_id=run_id)
            raise
    else:
        asyncio.create_task(CHAT_ORCHESTRATOR.run(request))

    latest = await RUN_STATE_STORE.get_run(run_id=run_id)
    if latest is None:
        raise HTTPException(status_code=404, detail={"code": "RUN_NOT_FOUND", "message": "运行不存在"})

    return JSONResponse(
        status_code=202,
        content={
            "run_id": run_id,
            "status": latest.status,
            "retry_count": latest.retry_count,
            "trace_id": latest.trace_id,
        },
    )
