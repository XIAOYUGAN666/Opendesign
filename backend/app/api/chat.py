"""对话 HTTP 与 WebSocket 路由（全新运行时架构）。"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.connection_manager import manager
from app.api.websocket import execution_controller
from app.core.db import get_db
from app.models.chat import ChatSession, Message
from app.runtime.config import SETTINGS
from app.runtime.orchestrator import ExecutionRequest, ORCHESTRATOR
from app.telemetry.tracing import new_run_id, new_trace_id

router = APIRouter()


# ─────────── HTTP 接口 ───────────

@router.get("/sessions")
async def list_sessions(db: AsyncSession = Depends(get_db)):
    """返回所有会话（按时间倒序）"""
    result = await db.execute(
        select(ChatSession).order_by(ChatSession.updated_at.desc())
    )
    sessions = result.scalars().all()
    return [
        {"id": s.id, "title": s.title, "updated_at": s.updated_at.isoformat()}
        for s in sessions
    ]


@router.post("/sessions")
async def create_session(db: AsyncSession = Depends(get_db)):
    """创建一个新的对话会话"""
    session = ChatSession()
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return {"id": session.id, "title": session.title}


@router.get("/sessions/{session_id}/messages")
async def get_messages(session_id: str, db: AsyncSession = Depends(get_db)):
    """查询指定会话的完整消息历史"""
    result = await db.execute(
        select(Message)
        .where(Message.session_id == session_id)
        .order_by(Message.created_at.asc())
    )
    messages = result.scalars().all()
    return [
        {"id": m.id, "role": m.role, "content": m.content, "created_at": m.created_at.isoformat()}
        for m in messages
    ]


# ─────────── WebSocket 接口 ───────────

@router.websocket("/ws/chat/{session_id}")
async def websocket_chat(session_id: str, websocket: WebSocket, db: AsyncSession = Depends(get_db)):
    """AI 推理双工通道：接收请求并转发统一图执行事件流。"""
    await manager.connect(session_id, websocket)
    try:
        while True:
            raw = await websocket.receive_text()
            data = json.loads(raw)

            if data.get("type") == "abort":
                execution_controller.request_abort(session_id)
                await manager.send_json(
                    session_id,
                    {
                        "type": "step",
                        "step": "已收到中止请求，当前任务将立即停止",
                    },
                )
                await manager.send_json(
                    session_id,
                    {
                        "role": "assistant",
                        "content": "任务已中止，可继续输入新指令。",
                    },
                )
                continue

            user_content = str(data.get("content", "")).strip()
            if not user_content:
                await manager.send_json(
                    session_id,
                    {
                        "type": "error",
                        "error": "content 不能为空",
                    },
                )
                continue

            # 持久化用户消息
            user_msg = Message(session_id=session_id, role="user", content=user_content)
            db.add(user_msg)
            await db.commit()

            graph_id = str(data.get("graph_id", SETTINGS.default_graph))
            model = str(data.get("model", SETTINGS.default_model))
            tool_calls = data.get("tool_calls", [])
            if not isinstance(tool_calls, list):
                tool_calls = []

            request = ExecutionRequest(
                session_id=session_id,
                user_input=user_content,
                graph_id=graph_id,
                model=model,
                tool_calls=tool_calls,
                trace_id=new_trace_id(),
                run_id=new_run_id(),
            )

            final_response = "任务已完成，但未返回文本结果。"
            async for event in ORCHESTRATOR.stream(
                request,
                should_abort=lambda: execution_controller.is_abort_requested(session_id),
            ):
                await manager.send_json(session_id, event)
                if event.get("type") == "final":
                    payload = event.get("payload", {})
                    if isinstance(payload, dict):
                        final_response = str(payload.get("final_response", final_response))
                if event.get("type") == "aborted":
                    final_response = "任务已中止，可继续输入新指令。"
                    execution_controller.consume_abort(session_id)

            assistant_msg = Message(session_id=session_id, role="assistant", content=final_response)
            db.add(assistant_msg)
            await db.commit()

            await manager.send_json(session_id, {"role": "assistant", "content": final_response})

    except WebSocketDisconnect:
        manager.disconnect(session_id)
