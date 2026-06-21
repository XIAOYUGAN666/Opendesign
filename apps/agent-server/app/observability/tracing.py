from __future__ import annotations

import os
from typing import Any

from app.observability.logging import configure_json_logging
from app.settings import Settings


def configure_observability(settings: Settings, stream: Any | None = None) -> None:
    configure_json_logging(stream)
    if settings.langsmith_api_key:
        os.environ["LANGSMITH_TRACING"] = "true"
        os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key
        os.environ.setdefault("LANGSMITH_PROJECT", "opendesign-agent-server")


def configure_tracing() -> None:
    return None
