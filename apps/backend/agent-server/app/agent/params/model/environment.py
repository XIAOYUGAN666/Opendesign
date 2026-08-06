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
    required = ("OPENAI_API_KEY", "DEEPSEEK_API_KEY")
    missing = tuple(name for name in required if not os.getenv(name, "").strip())
    if missing:
        raise MissingModelEnvironmentError(missing)

    return ModelEnvironment(
        openai_api_key=os.environ["OPENAI_API_KEY"],
        deepseek_api_key=os.environ["DEEPSEEK_API_KEY"],
    )
