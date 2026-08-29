from __future__ import annotations

import os
from dataclasses import dataclass


class MissingToolEnvironmentError(RuntimeError):
    def __init__(self, missing: tuple[str, ...]) -> None:
        self.missing = missing
        super().__init__(f"Missing required tool environment variables: {', '.join(missing)}")


@dataclass(frozen=True)
class ToolEnvironment:
    tavily_api_key: str | None = None


def load_tool_environment() -> ToolEnvironment:
    return ToolEnvironment(tavily_api_key=os.getenv("TAVILY_API_KEY") or None)
