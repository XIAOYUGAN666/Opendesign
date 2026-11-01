from __future__ import annotations

from typing import Literal


ModelId = Literal[
    "deepseek:deepseek-flash",
    "deepseek:deepseek-v4-pro",
    "openai:gpt-6-luna",
    "openai:gpt-6.1-terra",
]

ReasoningEffort = Literal["none", "low", "medium", "high", "xhigh", "max"]
