from __future__ import annotations

from app.agent.params.model.types import ModelId, ReasoningEffort


MODEL_IDS: tuple[ModelId, ...] = (
    "openai:gpt-5.4-2026-03-05",
    "openai:gpt-5.4-mini-2026-03-17",
    "openai:gpt-5.4-nano-2026-03-17",
    "deepseek:deepseek-v4-flash",
    "deepseek:deepseek-v4-pro",
)
BOOTSTRAP_MODEL_ID: ModelId = "deepseek:deepseek-v4-flash"

OPENAI_EFFORTS: dict[ModelId, set[ReasoningEffort]] = {
    "openai:gpt-5.4-2026-03-05": {"none", "low", "medium", "high", "xhigh"},
    "openai:gpt-5.4-mini-2026-03-17": {"none", "low", "medium", "high", "xhigh"},
    "openai:gpt-5.4-nano-2026-03-17": {"none", "low", "medium", "high"},
    "deepseek:deepseek-v4-flash": set(),
    "deepseek:deepseek-v4-pro": set(),
}
