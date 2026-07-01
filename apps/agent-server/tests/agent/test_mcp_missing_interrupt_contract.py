import logging

from app.agent.params.middleware.factory import create_middleware_param
from app.agent.params.middleware.missing_mcp_config import MissingMcpServerConfigMiddleware
from app.agent.params.middleware.runtime_mcp import RuntimeMCPToolsMiddleware
from app.agent.params.model import ModelEnvironment


def test_default_middleware_uses_runtime_mcp_instead_of_missing_config_interrupt() -> None:
    middleware = create_middleware_param(
        model_environment=ModelEnvironment(
            openai_api_key="openai",
            deepseek_api_key="deepseek",
        ),
        logger=logging.getLogger("test"),
    )

    assert any(isinstance(item, RuntimeMCPToolsMiddleware) for item in middleware)
    assert not any(
        isinstance(item, MissingMcpServerConfigMiddleware) for item in middleware
    )
