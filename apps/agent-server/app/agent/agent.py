from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any

from app.agent.capabilities.registry import merge_builtin_capabilities
from app.agent.deep_agent.factory import DeepAgentRunContract, create_governed_deep_agent
from app.agent.governance.graph import create_governance_graph
from app.agent.middleware.dynamic_capability_tools import DynamicCapabilityToolsMiddleware
from app.agent.model_routing import create_model_router
from app.agent.models import AgentRuntimeContext, DEFAULT_MODEL_ID, create_model_catalog
from app.agent.policy.resolver import load_builtin_harness_policy, resolve_policy
from app.agent.skill_loader import create_skills_backend
from app.agent.tools.dynamic_runtime import DynamicToolRuntime
from app.agent.tool_observability import create_tool_observability
from app.agent.tool_loader import load_tool_inventory
from app.capability_runtime.reader import read_capability_registry
from app.mcp.session_manager import McpSessionManager
from app.observability.tracing import configure_observability
from app.settings import load_settings
from app.tool_runtime.reader import read_tool_runtime_state


PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "system.md"


def load_system_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


async def make_agent(config: dict[str, Any] | None = None) -> Any:
    settings = load_settings()
    configure_observability(settings)
    models = create_model_catalog(settings)
    capability_registry = merge_builtin_capabilities(read_capability_registry())
    runtime_state = read_tool_runtime_state()
    session_manager = McpSessionManager()
    loaded_tools = await load_tool_inventory(
        capability_registry,
        runtime_state,
        session_manager=session_manager,
    )
    router = create_model_router(models, logging.getLogger("agent.model_routing"))
    tool_observability = create_tool_observability(logging.getLogger("agent.tools"))
    dynamic_capability_tools = DynamicCapabilityToolsMiddleware(
        DynamicToolRuntime(session_manager=session_manager)
    )
    skills_backend, skills = await asyncio.to_thread(create_skills_backend)

    policy = resolve_policy("unknown", load_builtin_harness_policy())
    deep_agent = create_governed_deep_agent(
        DeepAgentRunContract(
            model=models[DEFAULT_MODEL_ID],
            visible_tools=loaded_tools.tools,
            all_tools=loaded_tools.tools,
            system_prompt=load_system_prompt(),
            policy=policy,
            workflow_profile=None,
            backend=skills_backend,
            skills=skills,
            context_schema=AgentRuntimeContext,
            router=router,
            observability=tool_observability,
            dynamic_capability_tools=dynamic_capability_tools,
        )
    )
    return create_governance_graph(
        deep_agent=deep_agent,
        default_capability_registry=capability_registry,
        default_tool_runtime_state=runtime_state,
        default_inventory=loaded_tools.inventory,
    )
