from __future__ import annotations

from src.agent.runtime.context.schema import AgentRuntimeContext


def coerce_runtime_context(value: object) -> AgentRuntimeContext:
    if isinstance(value, AgentRuntimeContext):
        return value
    if value is None:
        return AgentRuntimeContext()
    return AgentRuntimeContext.model_validate(value)
