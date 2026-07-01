from __future__ import annotations

import logging
from typing import Any

from deepagents import create_deep_agent

from app.agent.params import assemble_agent_params
from app.agent.params.model import load_model_environment


async def make_agent(config: dict[str, Any] | None = None) -> Any:
    model_environment = load_model_environment()
    params = await assemble_agent_params(
        model_environment=model_environment,
        logger=logging.getLogger("agent"),
    )
    return create_deep_agent(**params)
