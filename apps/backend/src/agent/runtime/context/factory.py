from __future__ import annotations

from src.agent.runtime.context.schema import AgentRuntimeContext


def create_context_schema_param() -> type[AgentRuntimeContext]:
    return AgentRuntimeContext
