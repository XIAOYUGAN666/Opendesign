from __future__ import annotations

from typing import Any

from app.agent.params.model.types import ModelId, ReasoningEffort


MODEL_IDS: tuple[ModelId, ...] = (
    "openai:gpt-5.4-2026-03-05",
    "openai:gpt-5.4-mini-2026-03-17",
    "openai:gpt-5.4-nano-2026-03-17",
    "deepseek:deepseek-v4-flash",
    "deepseek:deepseek-v4-pro",
)
BOOTSTRAP_MODEL_ID: ModelId = "deepseek:deepseek-v4-flash"

MODEL_INIT_KWARGS: dict[ModelId, dict[str, Any]] = {
    "openai:gpt-5.4-2026-03-05": {
        "temperature": 0.2,
        "timeout": 60.0,
        "max_retries": 2,
    },
    "openai:gpt-5.4-mini-2026-03-17": {
        "temperature": 0.2,
        "timeout": 60.0,
        "max_retries": 2,
    },
    "openai:gpt-5.4-nano-2026-03-17": {
        "temperature": 0.2,
        "timeout": 60.0,
        "max_retries": 2,
    },
    "deepseek:deepseek-v4-flash": {
        "temperature": 0.5,
        "timeout": 60.0,
        "max_retries": 2,
    },
    "deepseek:deepseek-v4-pro": {
        "temperature": 0.5,
        "timeout": 60.0,
        "max_retries": 2,
    },
}

MODEL_REASONING_EFFORTS: dict[ModelId, set[ReasoningEffort]] = {
    "openai:gpt-5.4-2026-03-05": {"none", "low", "medium", "high", "xhigh"},
    "openai:gpt-5.4-mini-2026-03-17": {"none", "low", "medium", "high", "xhigh"},
    "openai:gpt-5.4-nano-2026-03-17": {"none", "low", "medium", "high", "xhigh"},
    "deepseek:deepseek-v4-flash": {"high", "max"},
    "deepseek:deepseek-v4-pro": {"high", "max"},
}
