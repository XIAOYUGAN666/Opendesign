"""Resolve role, launch and parent settings through the existing model catalog."""

import logging
from types import SimpleNamespace

from src.agent.models.catalog import MODEL_DEFAULT_EFFORT
from src.agent.models.selection import resolve_model_selection


def supports_collaboration_model(model: str | None) -> bool:
    return model is not None and model.startswith("openai:")


def select_child_model(role_model, role_effort, launch_model, launch_effort, parent):
    logger = logging.getLogger(__name__)
    inherited = resolve_model_selection(parent, logger)
    model = (launch_model or inherited.model) if role_model == "inherit" else role_model
    effort = role_effort if role_effort is not None else launch_effort
    if effort is None:
        effort = (
            MODEL_DEFAULT_EFFORT.get(model)
            if model != inherited.model else inherited.reasoning_effort
        )
    return resolve_model_selection(
        SimpleNamespace(
            model=model,
            reasoning_effort=effort,
        ),
        logger,
    )
