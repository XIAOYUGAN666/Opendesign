from __future__ import annotations

import logging

from deepagents import create_deep_agent

from app.agent.params import assemble_agent_params
from app.agent.params.model import load_model_environment


agent = create_deep_agent(
    **assemble_agent_params(
        model_environment=load_model_environment(),
        logger=logging.getLogger("agent"),
    )
)
