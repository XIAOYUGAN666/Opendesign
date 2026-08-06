from __future__ import annotations

from typing import Any

from app.agent.params.model.types import ModelId, ReasoningEffort


MODEL_IDS: tuple[ModelId, ...] = (
    "deepseek:deepseek-v4-flash",
    "deepseek:deepseek-v4-pro",
    "openai:gpt-5.6-luna",
    "openai:gpt-5.4-nano",
)
BOOTSTRAP_MODEL_ID: ModelId = "deepseek:deepseek-v4-flash"

MODEL_INIT_KWARGS: dict[ModelId, dict[str, Any]] = {
    "deepseek:deepseek-v4-flash": {
        "temperature": 0.5,
        "timeout": 60.0,
    },
    "deepseek:deepseek-v4-pro": {
        "temperature": 0.5,
        "timeout": 60.0,
    },
    "openai:gpt-5.6-luna": {
        "temperature": 0.2,
        "timeout": 60.0,
    },
    "openai:gpt-5.4-nano": {
        "temperature": 0.2,
        "timeout": 60.0,
    },
}

MODEL_REASONING_EFFORTS: dict[ModelId, set[ReasoningEffort]] = {
    "deepseek:deepseek-v4-flash": {"low", "high", "max"},
    "deepseek:deepseek-v4-pro": {"high", "max"},
    "openai:gpt-5.6-luna": {"low", "medium", "high", "xhigh"},
    "openai:gpt-5.4-nano": {"low", "medium", "high", "xhigh"},
}
