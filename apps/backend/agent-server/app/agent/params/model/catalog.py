from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.agent.params.model.types import ModelId, ReasoningEffort


MODEL_IDS: tuple[ModelId, ...] = (
    "deepseek:deepseek-flash",
    "deepseek:deepseek-v4-pro",
    "openai:gpt-6-luna",
    "openai:gpt-6.1-terra",
)
BOOTSTRAP_MODEL_ID: ModelId = "deepseek:deepseek-flash"


@dataclass(frozen=True)
class ModelCapacity:
    context_window: int
    max_output: int
    max_input: int | None = None


MODEL_CAPACITIES: dict[str, ModelCapacity] = {
    "deepseek:deepseek-flash": ModelCapacity(1_048_576, 393_216),
    "deepseek:deepseek-v4-pro": ModelCapacity(1_048_576, 393_216),
    "openai:gpt-6-luna": ModelCapacity(1_050_000, 128_000),
    "openai:gpt-6.1-terra": ModelCapacity(1_050_000, 128_000),
}


def resolve_input_limit(model_id: str, output_reserve: int | None) -> int | None:
    capacity = MODEL_CAPACITIES.get(model_id)
    if capacity is None:
        return None
    reserve = capacity.max_output if output_reserve is None else min(
        capacity.max_output, max(0, output_reserve)
    )
    available = capacity.context_window - reserve
    return min(available, capacity.max_input) if capacity.max_input is not None else available

MODEL_INIT_KWARGS: dict[ModelId, dict[str, Any]] = {
    "deepseek:deepseek-flash": {
        "temperature": 0.5,
        "timeout": 60.0,
    },
    "deepseek:deepseek-v4-pro": {
        "temperature": 0.5,
        "timeout": 60.0,
    },
    "openai:gpt-6-luna": {
        "timeout": 60.0,
        "use_responses_api": True,
        "store": False,
        "include": ["reasoning.encrypted_content"],
        "reasoning": {"summary": "detailed"},
    },
    "openai:gpt-6.1-terra": {
        "timeout": 60.0,
        "use_responses_api": True,
        "store": False,
        "include": ["reasoning.encrypted_content"],
        "reasoning": {"summary": "detailed"},
    },
}

MODEL_REASONING_EFFORTS: dict[ModelId, set[ReasoningEffort]] = {
    "deepseek:deepseek-flash": {"low", "high", "max"},
    "deepseek:deepseek-v4-pro": {"high", "max"},
    "openai:gpt-6-luna": {"none", "low", "medium", "high", "xhigh", "max"},
    "openai:gpt-6.1-terra": {"none", "low", "medium", "high", "xhigh", "max"},
}

MODEL_DEFAULT_EFFORT: dict[ModelId, ReasoningEffort] = {
    "deepseek:deepseek-flash": "high",
    "deepseek:deepseek-v4-pro": "high",
    "openai:gpt-6-luna": "medium",
    "openai:gpt-6.1-terra": "medium",
}
