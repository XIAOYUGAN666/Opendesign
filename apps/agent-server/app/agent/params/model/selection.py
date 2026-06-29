from __future__ import annotations

import logging
from dataclasses import dataclass

from app.agent.params.model.catalog import MODEL_IDS, OPENAI_EFFORTS
from app.agent.params.model.types import ModelId, ReasoningEffort
from app.settings import Settings


@dataclass(frozen=True)
class ModelSelection:
    model: ModelId
    reasoning_effort: ReasoningEffort | None


class ModelSelectionError(ValueError):
    pass


def enabled_model_ids(settings: Settings) -> tuple[ModelId, ...]:
    return tuple(model for model in MODEL_IDS if model in settings.enabled_model_ids)


def resolve_model_selection(
    context: object,
    settings: Settings,
    logger: logging.Logger,
) -> ModelSelection:
    requested = getattr(context, "model", None)
    if requested is None:
        raise ModelSelectionError("Runtime model selection is required")

    enabled = enabled_model_ids(settings)
    if requested not in enabled:
        raise ModelSelectionError(f"Requested disabled runtime model: {requested}")

    effort = getattr(context, "reasoning_effort", None)
    allowed_efforts = OPENAI_EFFORTS.get(requested, set())
    if effort not in allowed_efforts:
        effort = None

    logger.info(
        "model_selection_resolved",
        extra={"requested_model": requested, "resolved_model": requested},
    )
    return ModelSelection(model=requested, reasoning_effort=effort)
