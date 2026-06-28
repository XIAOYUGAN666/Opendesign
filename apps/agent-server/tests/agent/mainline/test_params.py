import logging

import pytest
from langchain_core.tools import tool

from app.agent.mainline.mcp import MissingMcpServerConfigMiddleware
from app.agent.mainline.params import assemble_mainline_params
from app.settings import Settings


@tool
def read_status() -> str:
    """Read local test status."""
    return "ok"


SETTINGS = Settings(
    deepseek_api_key="deepseek",
    openai_api_key="openai",
    langsmith_api_key=None,
    langsmith_project="opendesign-mainline-local",
    langsmith_endpoint=None,
    langsmith_workspace_id=None,
    enabled_model_ids=("openai:gpt-5.4-mini-2026-03-17",),
    default_model_id="openai:gpt-5.4-mini-2026-03-17",
)


@pytest.mark.asyncio
async def test_params_include_official_deep_agent_kwargs(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_load_mcp_tools(_config):
        return [read_status]

    monkeypatch.setattr("app.agent.mainline.params.load_mcp_tools", fake_load_mcp_tools)

    params = await assemble_mainline_params(
        settings=SETTINGS,
        mcp_server_config={"test": {"transport": "http", "url": "http://127.0.0.1:8765/mcp"}},
        logger=logging.getLogger("test"),
    )

    assert params["model"] is not None
    assert read_status in params["tools"]
    assert params["context_schema"].__name__ == "MainlineRuntimeContext"
    assert "response_format" in params
    assert "interrupt_on" in params
    missing_mcp_middleware = next(
        item
        for item in params["middleware"]
        if isinstance(item, MissingMcpServerConfigMiddleware)
    )
    assert missing_mcp_middleware.configured_servers == frozenset({"test"})
    assert "skills" in params
    assert "backend" in params
