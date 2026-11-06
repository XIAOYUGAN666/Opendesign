from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ModelEnvironment:
    openai_api_key: str
    deepseek_api_key: str


class MissingModelEnvironmentError(RuntimeError):
    def __init__(self, missing: tuple[str, ...]) -> None:
        self.missing = missing
        super().__init__(f"Missing required model environment variables: {', '.join(missing)}")


def load_model_environment() -> ModelEnvironment:
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    deepseek_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not openai_key and not deepseek_key:
        raise MissingModelEnvironmentError(("OPENAI_API_KEY", "DEEPSEEK_API_KEY"))
    return ModelEnvironment(openai_api_key=openai_key, deepseek_api_key=deepseek_key)
