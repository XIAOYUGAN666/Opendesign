from __future__ import annotations

import logging
from dataclasses import dataclass

from app.agent.params.model.catalog import (
    BOOTSTRAP_MODEL_ID,
    MODEL_IDS,
    MODEL_REASONING_EFFORTS,
)
from app.agent.params.model.types import ModelId, ReasoningEffort


@dataclass(frozen=True)
class ModelSelection:
    model: ModelId
    reasoning_effort: ReasoningEffort | None


class ModelSelectionError(ValueError):
    pass


def resolve_model_selection(
    context: object,
    logger: logging.Logger,
) -> ModelSelection:
    requested = getattr(context, "model", None)
    if requested is None:
        requested = BOOTSTRAP_MODEL_ID

    if requested not in MODEL_IDS:
        raise ModelSelectionError(f"Unknown runtime model: {requested}")

    effort = getattr(context, "reasoning_effort", None)
    allowed_efforts = MODEL_REASONING_EFFORTS.get(requested, set())
    if effort is not None and effort not in allowed_efforts:
        raise ModelSelectionError(
            f"Model {requested} does not support reasoning effort {effort}",
        )

    logger.info(
        "model_selection_resolved",
        extra={"requested_model": requested, "resolved_model": requested},
    )
    return ModelSelection(model=requested, reasoning_effort=effort)
