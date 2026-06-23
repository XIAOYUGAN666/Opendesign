from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any

from deepagents import create_deep_agent

from app.agent.governance.graph import create_governance_graph
from app.agent.model_routing import create_model_router
from app.agent.models import AgentRuntimeContext, DEFAULT_MODEL_ID, create_model_catalog
from app.agent.permissions import build_interrupt_policy
from app.agent.skill_loader import create_skills_backend
from app.agent.tool_filtering import create_tool_filtering
from app.agent.tool_observability import create_tool_observability
from app.agent.tool_loader import load_tool_inventory
from app.observability.tracing import configure_observability
from app.settings import load_settings
from app.tool_registry.reader import default_registry_path, read_tool_registry


PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "system.md"


def load_system_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


async def make_agent(config: dict[str, Any] | None = None) -> Any:
    settings = load_settings()
    configure_observability(settings)
    models = create_model_catalog(settings)
    registry_path = default_registry_path()
    registry = read_tool_registry(registry_path)
    tools = await load_tool_inventory(registry, registry_path=registry_path)
    interrupt_on = build_interrupt_policy(registry.tools)
    router = create_model_router(models, logging.getLogger("agent.model_routing"))
    tool_filtering = create_tool_filtering(registry_path, logging.getLogger("agent.tools"))
    tool_observability = create_tool_observability(logging.getLogger("agent.tools"))
    skills_backend, skills = await asyncio.to_thread(create_skills_backend)

    deep_agent = create_deep_agent(
        model=models[DEFAULT_MODEL_ID],
        tools=tools,
        system_prompt=load_system_prompt(),
        middleware=[router, tool_filtering, tool_observability],
        backend=skills_backend,
        skills=skills,
        context_schema=AgentRuntimeContext,
        interrupt_on=interrupt_on,
    )
    return create_governance_graph(deep_agent=deep_agent)
