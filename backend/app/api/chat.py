from __future__ import annotations

import asyncio
import os
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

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


def _ensure_user_role(role_context: RoleContext) -> None:
    if role_context.role != UserRole.user:
        raise HTTPException(status_code=403, detail={"code": "FORBIDDEN_SCOPE", "message": "仅 user 角色可访问"})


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


@router.post("/sessions/{thread_id}/runs")
async def create_run(
    thread_id: str,
    payload: CreateRunRequest,
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> JSONResponse:
    _ensure_user_role(role_context)

    thread = await RUN_STATE_STORE.get_thread(thread_id=thread_id)
    if thread is None:
        raise HTTPException(status_code=404, detail={"code": "THREAD_NOT_FOUND", "message": "会话不存在"})
    if thread.owner_user_id != ctx.user_id:
        raise HTTPException(status_code=403, detail={"code": "FORBIDDEN_SCOPE", "message": "无权访问该会话"})

    run_id = f"run_{uuid.uuid4().hex[:12]}"
    trace_id = uuid.uuid4().hex

    await RUN_STATE_STORE.upsert_run(
        RunRecord(
            run_id=run_id,
            thread_id=thread_id,
            status="queued",
            trace_id=trace_id,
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

    return JSONResponse(status_code=202, content={"run_id": run_id, "status": "queued", "trace_id": trace_id})


@router.get("/sessions/{thread_id}/runs/{run_id}")
async def get_run_status(
    thread_id: str,
    run_id: str,
    ctx: AuthContext = Depends(require_api_key),
    role_context: RoleContext = Depends(resolve_role_context),
) -> dict[str, Any]:
    _ensure_user_role(role_context)

    thread = await RUN_STATE_STORE.get_thread(thread_id=thread_id)
    if thread is None:
        raise HTTPException(status_code=404, detail={"code": "THREAD_NOT_FOUND", "message": "会话不存在"})
    if thread.owner_user_id != ctx.user_id:
        raise HTTPException(status_code=403, detail={"code": "FORBIDDEN_SCOPE", "message": "无权访问该会话"})

    run = await RUN_STATE_STORE.get_run(run_id=run_id)
    if run is None or run.thread_id != thread_id:
        raise HTTPException(status_code=404, detail={"code": "RUN_NOT_FOUND", "message": "运行不存在"})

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
