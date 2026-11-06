from __future__ import annotations

import os
from dataclasses import dataclass
from collections.abc import Mapping

from pydantic import SecretStr


class MissingToolEnvironmentError(RuntimeError):
    def __init__(self, missing: tuple[str, ...]) -> None:
        self.missing = missing
        super().__init__(f"Missing required tool environment variables: {', '.join(missing)}")


@dataclass(frozen=True)
class ToolEnvironment:
    tavily_api_key: str | None = None
    deepseek_search_api_key: SecretStr | None = None
    web_timeout_seconds: float = 30.0
    web_connect_timeout_seconds: float = 5.0
    web_response_max_bytes: int = 2 * 1024 * 1024
    web_content_max_bytes: int = 1024 * 1024


def load_tool_environment(environ: Mapping[str, str] | None = None) -> ToolEnvironment:
    values = os.environ if environ is None else environ
    key = values.get("DEEPSEEK_SEARCH_API_KEY", "").strip()
    return ToolEnvironment(
        tavily_api_key=values.get("TAVILY_API_KEY") or None,
        deepseek_search_api_key=SecretStr(key) if key else None,
    )
