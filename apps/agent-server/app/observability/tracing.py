from __future__ import annotations

import os
from typing import Any

from app.observability.logging import configure_json_logging
from app.settings import Settings

TRACE_INDEX_FIELDS = (
    "task_class",
    "route",
    "workflow_profile",
    "policy_id",
    "policy_version",
    "provider_runtime_revision",
    "error_class",
)


def configure_observability(settings: Settings, stream: Any | None = None) -> None:
    configure_json_logging(stream)
    if settings.langsmith_api_key:
        os.environ["LANGSMITH_TRACING"] = "true"
        os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key
        os.environ.setdefault("LANGSMITH_PROJECT", "opendesign-agent-server")


def configure_tracing() -> None:
    return None


def langsmith_trace_context(trace: dict[str, Any]) -> dict[str, Any]:
    metadata = {field: trace.get(field) for field in TRACE_INDEX_FIELDS}
    tags = [
        f"task_class:{metadata['task_class']}",
        f"route:{metadata['route']}",
    ]
    if metadata.get("workflow_profile"):
        tags.append(f"workflow:{metadata['workflow_profile']}")
    if metadata.get("error_class"):
        tags.append(f"error:{metadata['error_class']}")
    return {"metadata": metadata, "tags": tags}
