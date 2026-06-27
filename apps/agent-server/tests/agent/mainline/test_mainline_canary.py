import logging

import pytest
from langchain_core.tools import tool

from app.agent.mainline.params import assemble_mainline_params
from app.agent.mainline.schemas import MainlineArtifact
from app.settings import Settings


@tool
def read_workspace_summary() -> str:
    """Read a deterministic workspace summary for canary tests."""
    return "known fact: no project files are connected"


@pytest.mark.asyncio
async def test_canary_params_preserve_context_first_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_load_mcp_tools(_config):
        return [read_workspace_summary]

    monkeypatch.setattr("app.agent.mainline.params.load_mcp_tools", fake_load_mcp_tools)
    params = await assemble_mainline_params(
        settings=Settings(
            deepseek_api_key="deepseek",
            openai_api_key="openai",
            langsmith_api_key=None,
            langsmith_project="opendesign-mainline-local",
            langsmith_endpoint=None,
            langsmith_workspace_id=None,
            enabled_model_ids=("openai:gpt-5.4-mini-2026-03-17",),
            default_model_id="openai:gpt-5.4-mini-2026-03-17",
        ),
        mcp_server_config={},
        logger=logging.getLogger("test"),
    )

    assert params["response_format"] is MainlineArtifact
    assert any(getattr(tool, "name", "") == "read_workspace_summary" for tool in params["tools"])
    assert "context acquisition before interrupting" in params["system_prompt"].lower()
