"""会话模型辅助方法。"""

from __future__ import annotations

from app.models.chat import ChatSession


def bind_active_rfem_model(session: ChatSession, model_id: str | None) -> None:
    """绑定当前会话关联的 RFEM 模型 ID。"""
    session.active_rfem_model_id = model_id
