from __future__ import annotations

from typing import Literal


ModelId = Literal[
    "deepseek:deepseek-v4-flash",
    "deepseek:deepseek-v4-pro",
    "openai:gpt-5.6-luna",
    "openai:gpt-5.4-nano",
]

ReasoningEffort = Literal["none", "low", "medium", "high", "xhigh", "max"]
