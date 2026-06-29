import logging

import pytest
from langchain_core.tools import tool

from app.agent.params import assemble_agent_params
from app.agent.params.model import ModelEnvironment
from app.agent.params.response_format import AgentArtifact


@tool
def read_workspace_summary() -> str:
    """Read a deterministic workspace summary for canary tests."""
    return "known fact: no project files are connected"


@pytest.mark.asyncio
async def test_canary_params_preserve_context_first_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_load_mcp_tools(_config):
        return [read_workspace_summary]

    monkeypatch.setattr("app.agent.params.tools.factory.load_mcp_tools", fake_load_mcp_tools)
    params = await assemble_agent_params(
        model_environment=ModelEnvironment(openai_api_key="openai", deepseek_api_key="deepseek"),
        mcp_server_config={},
        logger=logging.getLogger("test"),
    )

    assert params["response_format"] is AgentArtifact
    assert any(getattr(tool, "name", "") == "read_workspace_summary" for tool in params["tools"])
    assert "context acquisition before interrupting" in params["system_prompt"].lower()
