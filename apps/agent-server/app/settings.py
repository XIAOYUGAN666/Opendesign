from __future__ import annotations

import os
from dataclasses import dataclass


REQUIRED_API_KEYS = ("DEEPSEEK_API_KEY", "OPENAI_API_KEY", "TAVILY_API_KEY")


class MissingSettingsError(RuntimeError):
    def __init__(self, missing: tuple[str, ...]) -> None:
        self.missing = missing
        super().__init__(f"Missing required environment variables: {', '.join(missing)}")


@dataclass(frozen=True)
class Settings:
    deepseek_api_key: str
    openai_api_key: str
    tavily_api_key: str
    langsmith_api_key: str | None
    model_timeout_seconds: float = 60.0
    model_max_retries: int = 2


def load_settings() -> Settings:
    missing = tuple(key for key in REQUIRED_API_KEYS if not os.getenv(key, "").strip())
    if missing:
        raise MissingSettingsError(missing)

    return Settings(
        deepseek_api_key=os.environ["DEEPSEEK_API_KEY"],
        openai_api_key=os.environ["OPENAI_API_KEY"],
        tavily_api_key=os.environ["TAVILY_API_KEY"],
        langsmith_api_key=os.getenv("LANGSMITH_API_KEY") or None,
    )
