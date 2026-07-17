from __future__ import annotations

import asyncio
import logging
from typing import Any

from app.agent.params.backend import create_backend_param
from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.coverage import validate_assembled_params
from app.agent.params.interrupt_on import create_interrupt_on
from app.agent.params.memory import create_memory_param
from app.agent.params.middleware import create_middleware_param
from app.agent.params.model import create_model_param
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.permissions import create_permissions_param
from app.agent.params.skills import create_skills_param
from app.agent.params.subagents import create_subagents_param
from app.agent.params.system_prompt import create_system_prompt_param
from app.agent.params.tools import create_tools_param


async def assemble_agent_params(
    *,
    model_environment: ModelEnvironment,
    logger: logging.Logger,
) -> dict[str, Any]:
    tools = await create_tools_param()
    backend = await asyncio.to_thread(create_backend_param)
    interrupt_on = create_interrupt_on()

    params: dict[str, Any] = {
        "model": create_model_param(model_environment=model_environment),
        "tools": tools,
        "system_prompt": create_system_prompt_param(),
        "middleware": create_middleware_param(
            model_environment=model_environment,
            logger=logger,
        ),
        "subagents": create_subagents_param(),
        "skills": create_skills_param(),
        "memory": create_memory_param(),
        "permissions": create_permissions_param(),
        "backend": backend,
        "context_schema": AgentRuntimeContext,
    }
    if interrupt_on is not None:
        params["interrupt_on"] = interrupt_on
    validate_assembled_params(params)
    return params
