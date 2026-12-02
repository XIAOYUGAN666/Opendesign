"""Normal Agent graph with an isolated web provider probe."""

from __future__ import annotations

import contextlib
import os
from pathlib import Path

from langchain_core.runnables import RunnableConfig
from langgraph_sdk.runtime import ServerRuntime

from src.agent.graphs.composition import build_agent_graph
from src.agent.graphs.main import open_workspace_execution

if os.environ.get("WEB_TOOL_E2E_FIXTURE") == "1":
    import socket
    import sys

    if "sitecustomize" not in sys.modules or socket.socket.connect.__module__ != "sitecustomize":
        raise RuntimeError("test fixture guard unavailable")
    from web_tool_probe import install_probe, model_assembly_scope

    _web_probe = install_probe(Path(os.environ["WEB_TOOL_E2E_LOG"]))


@contextlib.asynccontextmanager
async def agent(config: RunnableConfig, runtime: ServerRuntime):
    if os.environ.get("WEB_TOOL_E2E_FIXTURE") == "1":
        if runtime.execution_runtime is None:
            with model_assembly_scope("inspection", config):
                yield build_agent_graph(skills_sources=())
            return
        async with open_workspace_execution(config=config, runtime=runtime) as execution:
            with model_assembly_scope("execution", config):
                yield build_agent_graph(
                    backend=execution.session.backend,
                    workspace_session=execution.session,
                    effective_run_context=execution.effective_run_context,
                    skills_sources=(),
                )
        return
