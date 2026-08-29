from __future__ import annotations

from app.agent.params.context_schema.schema import AgentRuntimeContext


def create_context_schema_param() -> type[AgentRuntimeContext]:
    return AgentRuntimeContext
