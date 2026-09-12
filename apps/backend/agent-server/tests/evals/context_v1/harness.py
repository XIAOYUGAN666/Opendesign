"""Official-stack harness for local Context v1 contract tests.

The harness starts two real FastMCP HTTP processes, discovers them through the
official LangChain MCP adapter, and builds a Deep Agents instance from the
production parameter assembly.  It is test-only and never changes production
MCP configuration or connects to engineering software.
"""

from __future__ import annotations

import asyncio
import logging
import socket
import subprocess
import sys
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from deepagents import create_deep_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langgraph.checkpoint.memory import InMemorySaver

from app.agent.params import assemble_agent_params
from app.agent.params.middleware.approval.middleware import ApprovalPolicyMiddleware
from fastmcp import Client
from fastmcp.client.group import ClientGroup
from langchain.mcp import MCPAdapter
from app.agent.plugin_runtime.catalog import PluginToolCatalog, PluginToolEntry
from app.agent.params.middleware.approval.types import ToolIdentity, canonical_hash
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


async def discover_evaluation_catalog(*, providers: SyntheticProviderProcesses) -> PluginToolCatalog:
    entries = {}
    for connector_id, connection in providers.connections.items():
        async with MCPAdapter(ClientGroup({connector_id: Client(connection["url"])})) as adapter:
            tools = await adapter.list_tools(cache_mode="refresh")
        for tool in tools:
            native = tool.name.removeprefix(connector_id + "_")
            metadata = tool.metadata or {}
            annotations = metadata.get("mcp", {}).get("tool", {}).get("annotations") or {}
            digest = canonical_hash(annotations)
            risk = "unknown"
            if annotations.get("read_only_hint") is True and annotations.get("destructive_hint") is not True:
                risk = "read_only"
            elif annotations.get("destructive_hint") is True:
                risk = "destructive"
            elif annotations.get("destructive_hint") is False:
                risk = "write"
            entries[tool.name] = PluginToolEntry(
                identity=ToolIdentity(connector_id, native), adapter_tool_name=tool.name,
                native_tool_name=native, connector_instance_id=connector_id,
                generation=1, schema_digest=digest, tool=tool, metadata=metadata,
                risk=risk, annotation_revision=digest,
            )
    return PluginToolCatalog(entries)


async def discover_prefixed_tools(*, providers: SyntheticProviderProcesses) -> list[Any]:
    return (await discover_evaluation_catalog(providers=providers)).tools


async def create_assembled_evaluation_agent(
    *,
    providers: SyntheticProviderProcesses,
    responses: list[Any],
):
    """Construct, but do not alter, the production Deep Agents assembly seam."""
    catalog = await discover_evaluation_catalog(providers=providers)
    params = assemble_agent_params(
        plugin_catalog=catalog,
        model_environment=ModelEnvironment(
            openai_api_key="synthetic-openai-key",
            deepseek_api_key="synthetic-deepseek-key",
        ),
        logger=logging.getLogger(__name__),
    )
    params["model"] = ToolCallingFakeModel(responses=responses)
    middleware_param = []
    for middleware in params["middleware"]:
        # The production dynamic model selector would intentionally create a
        # real provider model.  This synthetic lifecycle harness replaces only
        # that live-provider seam with a deterministic fake chat model.
        if type(middleware).__name__ == "dynamic_model_switcher":
            continue
        middleware_param.append(middleware)
    params["middleware"] = middleware_param
    return create_deep_agent(**params, checkpointer=InMemorySaver())
