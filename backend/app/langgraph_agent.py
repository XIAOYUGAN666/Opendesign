from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator, Sequence
from typing import Any

from langchain.agents import create_agent
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph_sdk.runtime import ServerRuntime

from app.runtime.config import SETTINGS
from app.runtime.model_factory import build_chat_model, build_model_middleware

_MCP_CLIENT_CONTROL_KEYS = {
    "enabled",
    "retries",
    "timeout_seconds",
    "backoff_seconds",
    "tool",
    "tool_args",
    "default_args",
}


SYSTEM_PROMPT = (
    "你是 OpenDesign 工程助手。"
    "优先给出清晰、可执行、面向工程实践的回答。"
    "只有在用户需要外部实时信息、检索资料或调用系统能力时，才使用可用工具。"
    "不要编造工具没有返回的来源。"
    "当用户询问当前模型时，按服务端 DEFAULT_MODEL 配置回答。"
)


def _build_model() -> BaseChatModel:
    model_name = SETTINGS.default_model.strip()
    if model_name.lower().startswith("mock:"):
        return FakeListChatModel(
            responses=[
                "这是 mock 模型响应。请在 backend/.env 中设置 DEFAULT_MODEL 为真实模型以启用流式回答。"
            ]
        )
    return build_chat_model(model_name, SETTINGS.model_policy)


def _build_agent(tools: Sequence[BaseTool] | None = None):
    return create_agent(
        model=_build_model(),
        tools=list(tools or []),
        system_prompt=SYSTEM_PROMPT,
        middleware=build_model_middleware(
            model_policy=SETTINGS.model_policy,
            retry_policy=SETTINGS.model_retry_policy,
            fallback_enabled=SETTINGS.model_auto_fallback,
        ),
    )


def _build_mcp_client_servers(
    mcp_servers: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    client_servers: dict[str, dict[str, Any]] = {}
    for name, raw in mcp_servers.items():
        if not isinstance(raw, dict):
            continue
        if not bool(raw.get("enabled", True)):
            continue
        client_servers[name] = {
            key: value
            for key, value in raw.items()
            if key not in _MCP_CLIENT_CONTROL_KEYS and value is not None
        }
    return client_servers


async def _load_mcp_tools() -> list[BaseTool]:
    client_servers = _build_mcp_client_servers(SETTINGS.mcp_servers)
    if not client_servers:
        return []
    client = MultiServerMCPClient(client_servers)
    tools = await client.get_tools()
    return [tool for tool in tools if isinstance(tool, BaseTool)]


@contextlib.asynccontextmanager
async def make_graph(runtime: ServerRuntime) -> AsyncIterator[Any]:
    if runtime.execution_runtime:
        tools = await _load_mcp_tools()
        yield _build_agent(tools)
        return

    yield _build_agent([])
