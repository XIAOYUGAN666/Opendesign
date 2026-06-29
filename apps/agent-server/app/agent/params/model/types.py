from __future__ import annotations

from typing import Literal


ModelId = Literal[
    "openai:gpt-5.4-2026-03-05",
    "openai:gpt-5.4-mini-2026-03-17",
    "openai:gpt-5.4-nano-2026-03-17",
    "deepseek:deepseek-v4-flash",
    "deepseek:deepseek-v4-pro",
]

ReasoningEffort = Literal["none", "low", "medium", "high", "xhigh", "max"]
