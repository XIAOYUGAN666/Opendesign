import logging

import pytest

from app.agent.params import assemble_agent_params
from app.agent.params.middleware.runtime_mcp import RuntimeMCPToolsMiddleware
from app.agent.params.model import ModelEnvironment


@pytest.mark.asyncio
async def test_canary_params_preserve_context_first_contract() -> None:
    params = await assemble_agent_params(
        model_environment=ModelEnvironment(openai_api_key="openai", deepseek_api_key="deepseek"),
        logger=logging.getLogger("test"),
    )

    assert "response_format" not in params
    assert any(isinstance(item, RuntimeMCPToolsMiddleware) for item in params["middleware"])
    assert "context acquisition before interrupting" in params["system_prompt"].lower()
