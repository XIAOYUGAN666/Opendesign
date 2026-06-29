from __future__ import annotations

import os
from dataclasses import dataclass


DEFAULT_ENABLED_MODEL_IDS = (
    "openai:gpt-5.4-2026-03-05",
    "openai:gpt-5.4-mini-2026-03-17",
    "openai:gpt-5.4-nano-2026-03-17",
    "deepseek:deepseek-v4-flash",
    "deepseek:deepseek-v4-pro",
)


class MissingSettingsError(RuntimeError):
    def __init__(self, missing: tuple[str, ...]) -> None:
        self.missing = missing
        super().__init__(f"Missing required environment variables: {', '.join(missing)}")


@dataclass(frozen=True)
class Settings:
    deepseek_api_key: str
    openai_api_key: str
    tavily_api_key: str | None = None
    langsmith_api_key: str | None = None
    langsmith_project: str = "opendesign-agent-local"
    langsmith_endpoint: str | None = None
    langsmith_workspace_id: str | None = None
    enabled_model_ids: tuple[str, ...] = DEFAULT_ENABLED_MODEL_IDS
    model_timeout_seconds: float = 60.0
    model_max_retries: int = 2


def _parse_csv_env(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    raw = os.getenv(name, "")
    values = tuple(value.strip() for value in raw.split(",") if value.strip())
    return values or default


def load_settings() -> Settings:
    enabled_model_ids = _parse_csv_env("OPENDESIGN_ENABLED_MODEL_IDS", DEFAULT_ENABLED_MODEL_IDS)
    required: list[str] = []
    if any(model_id.startswith("openai:") for model_id in enabled_model_ids):
        required.append("OPENAI_API_KEY")
    if any(model_id.startswith("deepseek:") for model_id in enabled_model_ids):
        required.append("DEEPSEEK_API_KEY")

    missing = tuple(key for key in required if not os.getenv(key, "").strip())
    if missing:
        raise MissingSettingsError(missing)

    return Settings(
        deepseek_api_key=os.getenv("DEEPSEEK_API_KEY", ""),
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        tavily_api_key=os.getenv("TAVILY_API_KEY") or None,
        langsmith_api_key=os.getenv("LANGSMITH_API_KEY") or None,
        langsmith_project=os.getenv("LANGSMITH_PROJECT") or "opendesign-agent-local",
        langsmith_endpoint=os.getenv("LANGSMITH_ENDPOINT") or None,
        langsmith_workspace_id=os.getenv("LANGSMITH_WORKSPACE_ID") or None,
        enabled_model_ids=enabled_model_ids,
    )
