from __future__ import annotations

import os
from dataclasses import dataclass
from collections.abc import Mapping

from pydantic import SecretStr


@dataclass(frozen=True)
class ToolEnvironment:
    deepseek_search_api_key: SecretStr | None = None
    web_timeout_seconds: float = 30.0
    web_connect_timeout_seconds: float = 5.0
    web_response_max_bytes: int = 2 * 1024 * 1024
    web_content_max_bytes: int = 1024 * 1024


def load_tool_environment(environ: Mapping[str, str] | None = None) -> ToolEnvironment:
    values = os.environ if environ is None else environ
    key = values.get("DEEPSEEK_SEARCH_API_KEY", "").strip()
    return ToolEnvironment(
        deepseek_search_api_key=SecretStr(key) if key else None,
    )
