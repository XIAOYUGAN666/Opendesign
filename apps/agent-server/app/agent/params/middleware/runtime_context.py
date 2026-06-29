from __future__ import annotations

from app.agent.params.context_schema.schema import AgentRuntimeContext


def coerce_runtime_context(value: object) -> object:
    if isinstance(value, AgentRuntimeContext):
        return value
    if value is None or isinstance(value, dict):
        return AgentRuntimeContext.model_validate(value or {})
    return value
