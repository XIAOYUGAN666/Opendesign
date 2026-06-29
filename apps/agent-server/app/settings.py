from __future__ import annotations

import os
from dataclasses import dataclass


class MissingSettingsError(RuntimeError):
    def __init__(self, missing: tuple[str, ...]) -> None:
        self.missing = missing
        super().__init__(f"Missing required environment variables: {', '.join(missing)}")


@dataclass(frozen=True)
class Settings:
    tavily_api_key: str | None = None
    langsmith_api_key: str | None = None
    langsmith_project: str = "opendesign-agent-local"
    langsmith_endpoint: str | None = None
    langsmith_workspace_id: str | None = None


def load_settings() -> Settings:
    return Settings(
        tavily_api_key=os.getenv("TAVILY_API_KEY") or None,
        langsmith_api_key=os.getenv("LANGSMITH_API_KEY") or None,
        langsmith_project=os.getenv("LANGSMITH_PROJECT") or "opendesign-agent-local",
        langsmith_endpoint=os.getenv("LANGSMITH_ENDPOINT") or None,
        langsmith_workspace_id=os.getenv("LANGSMITH_WORKSPACE_ID") or None,
    )
