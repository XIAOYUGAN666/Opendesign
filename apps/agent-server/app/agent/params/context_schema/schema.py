from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from app.agent.params.model.types import ModelId, ReasoningEffort


class AgentRuntimeContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: ModelId | None = None
    reasoning_effort: ReasoningEffort | None = None
    current_date: str | None = None
    timezone: str = "Asia/Shanghai"
    locale: str = "zh-CN"
    user_id: str | None = None
    tenant_id: str | None = None
    project_id: str | None = None
    workspace_id: str | None = None
    thread_id: str | None = None
    user_role: str | None = None
    active_document_id: str | None = None
    selection_summary: str | None = None
    enabled_mcp_servers: tuple[str, ...] = ()
    feature_flags: tuple[str, ...] = ()
