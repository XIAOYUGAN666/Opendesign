"""Resolve role, launch and parent settings through the existing model catalog."""

import logging
from types import SimpleNamespace

from app.agent.params.model.catalog import MODEL_DEFAULT_EFFORT
from app.agent.params.model.selection import resolve_model_selection


def select_child_model(role_model, role_effort, launch_model, launch_effort, parent):
    logger = logging.getLogger(__name__)
    inherited = resolve_model_selection(parent, logger)
    model = launch_model or inherited.model
    effort = launch_effort
    if effort is None:
        effort = (
            MODEL_DEFAULT_EFFORT.get(model)
            if launch_model and launch_model != inherited.model else inherited.reasoning_effort
        )
    return resolve_model_selection(
        SimpleNamespace(
            model=model if role_model == "inherit" else role_model,
            reasoning_effort=role_effort or effort,
        ),
        logger,
    )
