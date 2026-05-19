from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.runtime.config import SETTINGS
from app.runtime.event_stream import EVENT_STREAM
from app.runtime.execution_control import execution_controller
from app.runtime.orchestrator import CHAT_ORCHESTRATOR, ChatRunRequest
from app.runtime.retry_policy import is_retryable
from app.security.api_key_auth import AuthContext, require_api_key
from app.security.role_guard import RoleContext, UserRole, resolve_role_context
from app.state.run_state_store import RUN_STATE_STORE, MessageRecord
from app.telemetry.audit import AUDIT_LOGGER

router = APIRouter(prefix="/v1/chat", tags=["chat-session"])


class RetryRunRequest(BaseModel):
    mode: str = Field(default="same_input")
    idempotency_key: str = Field(min_length=1)
    message: str | None = None


def _raise_runtime_error(status_code: int, code: str, message: str) -> None:
    raise HTTPException(status_code=status_code, detail={"code": code, "message": message})


def _ensure_user_role(role_context: RoleContext) -> None:
    if role_context.role != UserRole.user:
        _raise_runtime_error(403, "FORBIDDEN_SCOPE", "仅 user 角色可访问")


async def _ensure_thread_owner(*, thread_id: str, user_id: str) -> None:
    thread = await RUN_STATE_STORE.get_thread(thread_id=thread_id)
    if thread is None:
        _raise_runtime_error(404, "THREAD_NOT_FOUND", "会话不存在")
    if thread.owner_user_id != user_id:
        _raise_runtime_error(403, "FORBIDDEN_SCOPE", "无权访问该会话")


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
        _raise_runtime_error(404, "RUN_NOT_FOUND", "运行不存在")

    if RUN_STATE_STORE.has_retry_lock(run_id=run_id):
        _raise_runtime_error(409, "RETRY_IN_PROGRESS", "任务正在重试中")

    ok, reason = is_retryable(
        status=run.status,
        retry_count=run.retry_count,
        max_retries=run.max_retry,
    )
    if not ok:
        _raise_runtime_error(400, "TASK_NOT_RETRYABLE", reason)

    mode = payload.mode.strip().lower() or "same_input"
    if mode not in {"same_input", "rewrite_input"}:
        _raise_runtime_error(400, "INVALID_REQUEST", "不支持的重试模式")

    message = run.last_user_message.strip()
    if mode == "rewrite_input":
        message = (payload.message or "").strip()
        if not message:
            _raise_runtime_error(400, "INVALID_REQUEST", "改写输入不能为空")
    if not message:
        messages = await RUN_STATE_STORE.list_thread_messages(thread_id=thread_id, limit=50)
        for item in reversed(messages):
            if item.role == "user" and item.content.strip():
                message = item.content.strip()
                break
    if not message:
        _raise_runtime_error(400, "INVALID_REQUEST", "无法确定重试输入")

    if not RUN_STATE_STORE.acquire_retry_lock(run_id=run_id):
        _raise_runtime_error(409, "RETRY_IN_PROGRESS", "任务正在重试中")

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
        _raise_runtime_error(404, "RUN_NOT_FOUND", "运行不存在")

    return JSONResponse(
        status_code=202,
        content={
            "run_id": run_id,
            "status": latest.status,
            "retry_count": latest.retry_count,
            "trace_id": latest.trace_id,
        },
    )


@router.post("/sessions/{thread_id}/runs/{run_id}/cancel")
async def cancel_chat_run(
    thread_id: str,
    run_id: str,
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> JSONResponse:
    _ensure_user_role(role_context)
    await _ensure_thread_owner(thread_id=thread_id, user_id=ctx.user_id)

    run = await RUN_STATE_STORE.get_run(run_id=run_id)
    if run is None or run.thread_id != thread_id:
        _raise_runtime_error(404, "RUN_NOT_FOUND", "运行不存在")

    terminal_statuses = {"completed", "failed_retryable", "failed_terminal", "cancelled"}
    if run.status in terminal_statuses:
        RUN_STATE_STORE.release_retry_lock(run_id=run_id)
        return JSONResponse(
            status_code=200,
            content={
                "run_id": run_id,
                "status": run.status,
                "retry_count": run.retry_count,
                "trace_id": run.trace_id,
            },
        )

    execution_controller.request_abort(run_id)
    cancelled = await RUN_STATE_STORE.upsert_run(
        run.model_copy(update={"status": "cancelled", "error_code": "RUN_CANCELLED"})
    )
    RUN_STATE_STORE.release_retry_lock(run_id=run_id)

    await RUN_STATE_STORE.append_thread_message(
        MessageRecord(
            message_id=f"msg_cancel_{run_id}",
            thread_id=thread_id,
            role="assistant",
            content="运行已取消",
        )
    )
    EVENT_STREAM.publish(
        event_type="cancel_ack",
        thread_id=thread_id,
        run_id=run_id,
        trace_id=run.trace_id,
        payload={"code": "RUN_CANCELLED", "message": "运行已取消"},
    )
    AUDIT_LOGGER.write(
        actor_id=ctx.user_id,
        actor_role="user",
        action="chat.run.cancelled",
        target_type="chat_run",
        target_id=run_id,
        result="cancelled",
        trace_id=run.trace_id,
        run_id=run_id,
        thread_id=thread_id,
        details={"source": "api"},
    )

    return JSONResponse(
        status_code=202,
        content={
            "run_id": run_id,
            "status": cancelled.status,
            "retry_count": cancelled.retry_count,
            "trace_id": cancelled.trace_id,
        },
    )
