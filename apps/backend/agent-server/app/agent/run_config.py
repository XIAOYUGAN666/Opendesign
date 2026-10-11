from __future__ import annotations

from collections.abc import Mapping

from langchain_core.runnables import RunnableConfig


ROOT_MAX_CONCURRENCY = 3
GRAPH_SCHEMA_VERSION = "agent-sources-20261010"


def normalize_run_config(config: RunnableConfig | None) -> RunnableConfig:
    """Set the public graph executor bound without changing other run options."""
    if config is None:
        return {"max_concurrency": ROOT_MAX_CONCURRENCY}
    if not isinstance(config, dict):
        raise ValueError("INVALID_RUN_CONFIG")
    limit = config.get("max_concurrency")
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError("INVALID_RUN_CONFIG")
    if "configurable" in config and not isinstance(config["configurable"], dict):
        raise ValueError("INVALID_RUN_CONFIG")
    return {**config, "max_concurrency": ROOT_MAX_CONCURRENCY}


def require_graph_schema_version(metadata: Mapping[str, object]) -> None:
    if metadata.get("graph_schema_version") != GRAPH_SCHEMA_VERSION:
        raise ValueError("GRAPH_SCHEMA_VERSION_UNSUPPORTED")
