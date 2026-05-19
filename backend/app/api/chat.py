from __future__ import annotations

import asyncio
import os
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from app.runtime.config import SETTINGS
from app.runtime.orchestrator import CHAT_ORCHESTRATOR, ChatRunRequest
from app.security.api_key_auth import AuthContext, require_api_key
from app.security.role_guard import RoleContext, UserRole, resolve_role_context
from app.state.run_state_store import RUN_STATE_STORE, RunRecord, ThreadRecord

router = APIRouter(prefix="/v1/chat", tags=["chat"])


class CreateSessionRequest(BaseModel):
    title: str = Field(default="", max_length=200)


class CreateRunRequest(BaseModel):
    message: str = Field(min_length=1)
    idempotency_key: str = Field(min_length=1)


class EditMessageRequest(BaseModel):
    content: str = Field(min_length=1)
    idempotency_key: str = Field(min_length=1)

    @field_validator("content")
    @classmethod
    def _content_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("消息内容不能为空")
        return cleaned


def _ensure_user_role(role_context: RoleContext) -> None:
    if role_context.role != UserRole.user:
        raise HTTPException(
            status_code=403,
            detail={"code": "FORBIDDEN_SCOPE", "message": "仅 user 角色可访问"},
        )


async def _ensure_thread_owner(*, thread_id: str, user_id: str) -> ThreadRecord:
    thread = await RUN_STATE_STORE.get_thread(thread_id=thread_id)
    if thread is None or thread.status == "deleted":
        raise HTTPException(
            status_code=404,
            detail={"code": "THREAD_NOT_FOUND", "message": "会话不存在"},
        )
    if thread.owner_user_id != user_id:
        raise HTTPException(
            status_code=403,
            detail={"code": "FORBIDDEN_SCOPE", "message": "无权访问该会话"},
        )
    return thread


@router.post("/sessions")
async def create_session(
    payload: CreateSessionRequest,
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> JSONResponse:
    _ensure_user_role(role_context)

    thread_id = f"th_{uuid.uuid4().hex[:12]}"
    now_iso = datetime.now(timezone.utc).isoformat()
    record = await RUN_STATE_STORE.upsert_thread(
        ThreadRecord(
            thread_id=thread_id,
            owner_user_id=ctx.user_id,
            title=payload.title.strip(),
            status="active",
            created_at=now_iso,
            updated_at=now_iso,
        )
    )
    return JSONResponse(
        status_code=201,
        content={
            "thread_id": record.thread_id,
            "status": record.status,
            "created_at": record.created_at,
        },
    )


@router.get("/sessions")
async def list_sessions(
    limit: int = Query(default=50, ge=1, le=200),
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> dict[str, Any]:
    _ensure_user_role(role_context)

    threads = await RUN_STATE_STORE.list_threads(owner_user_id=ctx.user_id, limit=limit)
    items: list[dict[str, Any]] = []
    for thread in threads:
        messages = await RUN_STATE_STORE.list_thread_messages(thread_id=thread.thread_id, limit=200)
        first_user = next(
            (
                item.content.strip()
                for item in messages
                if item.role == "user" and item.content.strip()
            ),
            "",
        )
        last_message = messages[-1].content.strip() if messages else ""
        items.append(
            {
                "thread_id": thread.thread_id,
                "status": thread.status,
                "title": thread.title.strip() or first_user[:32] or "新对话",
                "last_message": last_message[:80],
                "message_count": len(messages),
                "created_at": thread.created_at,
                "updated_at": thread.updated_at,
            }
        )
    return {"sessions": items}


@router.delete("/sessions/{thread_id}", status_code=204)
async def delete_session(
    thread_id: str,
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> Response:
    _ensure_user_role(role_context)
    await _ensure_thread_owner(thread_id=thread_id, user_id=ctx.user_id)

    deleted = await RUN_STATE_STORE.delete_thread(thread_id=thread_id, owner_user_id=ctx.user_id)
    if not deleted:
        raise HTTPException(
            status_code=404,
            detail={"code": "THREAD_NOT_FOUND", "message": "会话不存在"},
        )
    return Response(status_code=204)


@router.post("/sessions/{thread_id}/runs")
async def create_run(
    thread_id: str,
    payload: CreateRunRequest,
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> JSONResponse:
    _ensure_user_role(role_context)

    await _ensure_thread_owner(thread_id=thread_id, user_id=ctx.user_id)

    run_id = f"run_{uuid.uuid4().hex[:12]}"
    trace_id = uuid.uuid4().hex

    await RUN_STATE_STORE.upsert_run(
        RunRecord(
            run_id=run_id,
            thread_id=thread_id,
            status="queued",
            trace_id=trace_id,
            last_user_message=payload.message.strip(),
        )
    )

    request = ChatRunRequest(
        thread_id=thread_id,
        run_id=run_id,
        trace_id=trace_id,
        user_id=ctx.user_id,
        message=payload.message,
        mcp_servers=SETTINGS.mcp_servers,
    )

    inline = os.getenv("CHAT_RUN_INLINE", "1").strip() == "1"
    if inline:
        await CHAT_ORCHESTRATOR.run(request)
    else:
        asyncio.create_task(CHAT_ORCHESTRATOR.run(request))

    return JSONResponse(
        status_code=202,
        content={"run_id": run_id, "status": "queued", "trace_id": trace_id},
    )


@router.get("/sessions/{thread_id}/messages")
async def list_thread_messages(
    thread_id: str,
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> dict[str, Any]:
    _ensure_user_role(role_context)
    await _ensure_thread_owner(thread_id=thread_id, user_id=ctx.user_id)

    items = await RUN_STATE_STORE.list_thread_messages(thread_id=thread_id, limit=200)
    return {"thread_id": thread_id, "items": [item.model_dump() for item in items]}


@router.put("/sessions/{thread_id}/messages/{message_id}")
async def edit_message_and_rerun(
    thread_id: str,
    message_id: str,
    payload: EditMessageRequest,
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> JSONResponse:
    _ensure_user_role(role_context)
    await _ensure_thread_owner(thread_id=thread_id, user_id=ctx.user_id)

    source_message = await RUN_STATE_STORE.get_thread_message(
        thread_id=thread_id,
        message_id=message_id,
    )
    if source_message is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "MESSAGE_NOT_FOUND", "message": "消息不存在"},
        )
    if source_message.role != "user":
        raise HTTPException(
            status_code=400,
            detail={"code": "NON_RETRYABLE_VALIDATION", "message": "仅支持编辑 user 消息"},
        )

    edited_message = await RUN_STATE_STORE.edit_thread_message(
        thread_id=thread_id,
        message_id=message_id,
        new_content=payload.content,
    )
    if edited_message is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "MESSAGE_NOT_FOUND", "message": "消息不存在"},
        )

    run_id = f"run_{uuid.uuid4().hex[:12]}"
    trace_id = uuid.uuid4().hex
    await RUN_STATE_STORE.upsert_run(
        RunRecord(
            run_id=run_id,
            thread_id=thread_id,
            status="queued",
            trace_id=trace_id,
            last_user_message=edited_message.content.strip(),
            last_retry_mode="rewrite_input",
        )
    )

    request = ChatRunRequest(
        thread_id=thread_id,
        run_id=run_id,
        trace_id=trace_id,
        user_id=ctx.user_id,
        message=edited_message.content,
        mcp_servers=SETTINGS.mcp_servers,
        skip_append_user_message=True,
        context_until_message_id=edited_message.message_id,
    )

    inline = os.getenv("CHAT_RUN_INLINE", "1").strip() == "1"
    if inline:
        await CHAT_ORCHESTRATOR.run(request)
    else:
        asyncio.create_task(CHAT_ORCHESTRATOR.run(request))

    return JSONResponse(
        status_code=202,
        content={
            "run_id": run_id,
            "status": "queued",
            "trace_id": trace_id,
            "message": edited_message.model_dump(),
        },
    )


@router.get("/sessions/{thread_id}/runs/{run_id}")
async def get_run_status(
    thread_id: str,
    run_id: str,
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> dict[str, Any]:
    _ensure_user_role(role_context)

    await _ensure_thread_owner(thread_id=thread_id, user_id=ctx.user_id)

    run = await RUN_STATE_STORE.get_run(run_id=run_id)
    if run is None or run.thread_id != thread_id:
        raise HTTPException(
            status_code=404,
            detail={"code": "RUN_NOT_FOUND", "message": "运行不存在"},
        )
    await RUN_STATE_STORE.release_retry_lock_if_terminal(run_id=run_id)

    steps = await RUN_STATE_STORE.list_steps(run_id=run_id)
    citations = await RUN_STATE_STORE.list_citations(run_id=run_id)
    current_step_seq = max((step.seq for step in steps), default=0)

    return {
        "run_id": run.run_id,
        "status": run.status,
        "current_step_seq": current_step_seq,
        "retry_count": run.retry_count,
        "trace_id": run.trace_id,
        "final_answer": run.final_answer,
        "citations": [citation.model_dump() for citation in citations],
    }
