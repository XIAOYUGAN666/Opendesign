"""Run one controlled synthetic trace probe and save only its structural shape.

This command is intentionally unavailable without explicit LangSmith and model
credentials.  It is a gate before evaluator implementation, not a fallback
local trajectory store.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from deepagents import create_deep_agent
from langchain_core.tracers.langchain import wait_for_all_tracers
from langgraph.checkpoint.memory import InMemorySaver
from langsmith import Client

from app.agent.params import assemble_agent_params
from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.middleware.runtime_mcp import RuntimeMCPToolsMiddleware
from app.agent.params.middleware.runtime_mcp_config import RuntimeMCPConfigSource
from app.agent.params.model import load_model_environment

from .harness import running_synthetic_providers, write_temporary_mcp_config


PROJECT = "opendesign-context-v1-shape"
PROBE_NAME = "opendesign-context-v1-trace-shape"
SHAPE_PATH = Path(".run/context-v1-trace-shape.json")


def _require_probe_credentials() -> None:
    missing = [name for name in ("LANGSMITH_API_KEY",) if not os.getenv(name)]
    if missing:
        raise SystemExit(
            "LANGSMITH_API_KEY is required for the controlled Context v1 trace probe."
        )
    if not os.getenv("OPENAI_API_KEY") or not os.getenv("DEEPSEEK_API_KEY"):
        raise SystemExit(
            "OPENAI_API_KEY and DEEPSEEK_API_KEY are required by the current model catalog."
        )


def _run_shape(run: Any) -> dict[str, Any]:
    return {
        "name": str(getattr(run, "name", "")),
        "run_type": str(getattr(run, "run_type", "")),
        "input_keys": sorted((getattr(run, "inputs", None) or {}).keys()),
        "output_keys": sorted((getattr(run, "outputs", None) or {}).keys()),
        "metadata_keys": sorted((getattr(run, "extra", {}) or {}).get("metadata", {}).keys()),
        "children": [_run_shape(child) for child in getattr(run, "child_runs", [])],
    }


async def _run_probe() -> dict[str, Any]:
    environment = load_model_environment()
    started = datetime.now(timezone.utc)
    async with running_synthetic_providers() as providers:
        config_directory = Path(".run/context-v1-mcp")
        config_directory.mkdir(parents=True, exist_ok=True)
        config_path = write_temporary_mcp_config(
            directory=config_directory,
            providers=providers,
        )
        params = await assemble_agent_params(
            model_environment=environment,
            logger=logging.getLogger(__name__),
        )
        params["middleware"] = [
            RuntimeMCPToolsMiddleware(
                config_source=RuntimeMCPConfigSource(path=config_path),
                logger=logging.getLogger(__name__),
            )
            if isinstance(middleware, RuntimeMCPToolsMiddleware)
            else middleware
            for middleware in params["middleware"]
        ]
        agent = create_deep_agent(**params, checkpointer=InMemorySaver())
        await agent.ainvoke(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": (
                            "For synthetic source hall-mm and target analysis-a, "
                            "query state first and explain the required safe import steps."
                        ),
                    }
                ]
            },
            config={
                "configurable": {"thread_id": "context-v1-shape"},
                "run_name": PROBE_NAME,
                "tags": ["opendesign-context-v1-shape"],
            },
            context=AgentRuntimeContext(web_search_enabled=False),
        )
    wait_for_all_tracers()
    client = Client()
    roots = list(
        client.list_runs(
            project_name=os.environ.get("LANGSMITH_PROJECT", PROJECT),
            is_root=True,
            start_time=started,
            limit=20,
        )
    )
    matching = [run for run in roots if getattr(run, "name", "") == PROBE_NAME]
    if not matching:
        raise RuntimeError("No root trace for the controlled Context v1 probe was found.")
    root = client.read_run(matching[0].id, load_child_runs=True)
    return _run_shape(root)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", required=True, choices=("hitl-approve",))
    args = parser.parse_args()
    del args
    _require_probe_credentials()
    shape = asyncio.run(_run_probe())
    SHAPE_PATH.parent.mkdir(parents=True, exist_ok=True)
    SHAPE_PATH.write_text(json.dumps(shape, indent=2), encoding="utf-8")
    print(f"Wrote sanitized trace shape to {SHAPE_PATH}")


if __name__ == "__main__":
    main()
