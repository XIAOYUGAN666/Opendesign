"""Official-stack harness for local Context v1 contract tests.

The harness starts two real FastMCP HTTP processes, discovers them through the
official LangChain MCP adapter, and builds a Deep Agents instance from the
production parameter assembly.  It is test-only and never changes production
MCP configuration or connects to engineering software.
"""

from __future__ import annotations

import asyncio
import json
import logging
import socket
import subprocess
import sys
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from deepagents import create_deep_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langgraph.checkpoint.memory import InMemorySaver

from app.agent.params import assemble_agent_params
from app.agent.params.middleware.approval.middleware import ApprovalPolicyMiddleware
from app.agent.params.middleware.runtime_mcp import RuntimeMCPToolsMiddleware
from app.agent.params.middleware.runtime_mcp_config import RuntimeMCPConfigSource
from app.agent.params.model import ModelEnvironment

from .synthetic_providers import SOURCE_CAD, TARGET_ANALYSIS

SOURCE_CAD_CONNECTOR_INSTANCE_ID = "ci_11111111111111111111111111111111"
TARGET_ANALYSIS_CONNECTOR_INSTANCE_ID = "ci_22222222222222222222222222222222"


class ToolCallingFakeModel(FakeMessagesListChatModel):
    """Deterministic test model that accepts Deep Agents' official tool binding."""

    def bind_tools(self, tools: list[Any], **kwargs: Any) -> "ToolCallingFakeModel":
        del tools, kwargs
        return self


def _available_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def _wait_until_listening(port: int, process: subprocess.Popen[bytes]) -> None:
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Synthetic FastMCP provider exited with {process.returncode}.")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                return
        except OSError:
            time.sleep(0.05)
    raise TimeoutError(f"Synthetic FastMCP provider did not become ready on port {port}")


def _stop_process(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=3)


class SyntheticProviderProcesses:
    """Own two short-lived local FastMCP HTTP processes and their endpoints."""

    def __init__(self) -> None:
        self.source_port = _available_port()
        self.target_port = _available_port()
        self._processes: list[subprocess.Popen[bytes]] = []

    @property
    def source_url(self) -> str:
        return f"http://127.0.0.1:{self.source_port}/mcp"

    @property
    def target_url(self) -> str:
        return f"http://127.0.0.1:{self.target_port}/mcp"

    @property
    def connections(self) -> dict[str, dict[str, str]]:
        return {
            SOURCE_CAD_CONNECTOR_INSTANCE_ID: {
                "transport": "http",
                "url": self.source_url,
            },
            TARGET_ANALYSIS_CONNECTOR_INSTANCE_ID: {
                "transport": "http",
                "url": self.target_url,
            },
        }

    async def start(self) -> None:
        for provider, port in (
            (SOURCE_CAD, self.source_port),
            (TARGET_ANALYSIS, self.target_port),
        ):
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "tests.evals.context_v1.synthetic_providers",
                    provider,
                    "--port",
                    str(port),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self._processes.append(process)
            await asyncio.to_thread(_wait_until_listening, port, process)

    async def close(self) -> None:
        await asyncio.gather(
            *(asyncio.to_thread(_stop_process, process) for process in reversed(self._processes)),
        )
        self._processes.clear()


@asynccontextmanager
async def running_synthetic_providers() -> AsyncIterator[SyntheticProviderProcesses]:
    providers = SyntheticProviderProcesses()
    await providers.start()
    try:
        yield providers
    finally:
        await providers.close()


def write_temporary_mcp_config(
    *,
    directory: Path,
    providers: SyntheticProviderProcesses,
) -> Path:
    """Write an official HTTP MCP config used only by the current test run."""
    path = directory / ".mcp.json"
    path.write_text(
        json.dumps({"mcpServers": providers.connections}, indent=2),
        encoding="utf-8",
    )
    return path


async def discover_prefixed_tools(
    *,
    config_path: Path,
) -> list[Any]:
    """Discover real local FastMCP tools through the production MCP adapter."""
    middleware = RuntimeMCPToolsMiddleware(
        config_source=RuntimeMCPConfigSource(path=config_path),
        logger=logging.getLogger(__name__),
    )
    return (await middleware.discover_registry()).tools


async def create_assembled_evaluation_agent(
    *,
    config_path: Path,
    responses: list[Any],
):
    """Construct, but do not alter, the production Deep Agents assembly seam."""
    params = await assemble_agent_params(
        model_environment=ModelEnvironment(
            openai_api_key="synthetic-openai-key",
            deepseek_api_key="synthetic-deepseek-key",
        ),
        logger=logging.getLogger(__name__),
    )
    params["model"] = ToolCallingFakeModel(responses=responses)
    runtime_mcp = RuntimeMCPToolsMiddleware(
        config_source=RuntimeMCPConfigSource(path=config_path),
        logger=logging.getLogger(__name__),
    )
    middleware_param = []
    for middleware in params["middleware"]:
        # The production dynamic model selector would intentionally create a
        # real provider model.  This synthetic lifecycle harness replaces only
        # that live-provider seam with a deterministic fake chat model.
        if type(middleware).__name__ == "dynamic_model_switcher":
            continue
        if isinstance(middleware, RuntimeMCPToolsMiddleware):
            middleware_param.append(runtime_mcp)
            continue
        if isinstance(middleware, ApprovalPolicyMiddleware):
            middleware.registry_service = runtime_mcp
        middleware_param.append(middleware)
    params["middleware"] = middleware_param
    return create_deep_agent(**params, checkpointer=InMemorySaver())
