from __future__ import annotations

from typing import Any

from app.agent.params.model.types import ModelId, ReasoningEffort


MODEL_IDS: tuple[ModelId, ...] = (
    "deepseek:deepseek-flash",
    "deepseek:deepseek-v4-pro",
    "openai:gpt-6-luna",
)
BOOTSTRAP_MODEL_ID: ModelId = "deepseek:deepseek-flash"

MODEL_INIT_KWARGS: dict[ModelId, dict[str, Any]] = {
    "deepseek:deepseek-flash": {
        "temperature": 0.5,
        "timeout": 60.0,
        "use_responses_api": True,
    },
    "deepseek:deepseek-v4-pro": {
        "temperature": 0.5,
        "timeout": 60.0,
        "use_responses_api": True,
    },
    "openai:gpt-6-luna": {
        "timeout": 60.0,
        "use_responses_api": True,
        "store": False,
        "include": ["reasoning.encrypted_content"],
    },
}

MODEL_REASONING_EFFORTS: dict[ModelId, set[ReasoningEffort]] = {
    "deepseek:deepseek-flash": {"low", "high", "max"},
    "deepseek:deepseek-v4-pro": {"high", "max"},
    "openai:gpt-6-luna": {"none", "low", "medium", "high", "xhigh", "max"},
}
