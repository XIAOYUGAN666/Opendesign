from __future__ import annotations

from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langgraph.types import interrupt

from app.agent.params.context_schema import AgentRuntimeContext


def missing_mcp_interrupt_value(server_name: str) -> dict[str, object]:
    return {
        "type": "missing_mcp_server_config",
        "server": server_name,
        "required_action": "install_start_or_authorize_mcp_server",
        "resume_payload": {
            "transport": "http",
            "url": "http://127.0.0.1:<port>/mcp",
        },
    }


class MissingMcpServerConfigMiddleware(AgentMiddleware):
    tools = ()

    def __init__(self, configured_servers: set[str] | frozenset[str]) -> None:
        self.configured_servers = frozenset(configured_servers)

    def before_agent(self, _state: dict[str, Any], runtime: Any) -> None:
        context = runtime.context
        runtime_context = context if isinstance(context, AgentRuntimeContext) else AgentRuntimeContext()
        missing_servers = sorted(set(runtime_context.enabled_mcp_servers) - self.configured_servers)
        if missing_servers:
            interrupt(missing_mcp_interrupt_value(missing_servers[0]))

    async def abefore_agent(self, state: dict[str, Any], runtime: Any) -> None:
        self.before_agent(state, runtime)
