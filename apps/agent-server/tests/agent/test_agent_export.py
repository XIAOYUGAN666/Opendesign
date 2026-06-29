import inspect
from pathlib import Path

import pytest

from app.agent import agent
from app.agent.agent import make_agent
from app.agent.params.model import ModelEnvironment


def test_make_agent_is_async_factory() -> None:
    assert inspect.iscoroutinefunction(make_agent)


def test_agent_module_does_not_expose_custom_observability_shim() -> None:
    legacy_name = "".join(("configure_", "observability"))
    assert not hasattr(agent, legacy_name)


@pytest.mark.asyncio
async def test_make_agent_default_config_path_does_not_call_cwd(monkeypatch: pytest.MonkeyPatch) -> None:
    class ModulePath:
        def __new__(cls, *args, **kwargs):
            return Path(*args, **kwargs)

        @classmethod
        def cwd(cls) -> Path:
            raise AssertionError("make_agent must not call Path.cwd inside LangGraph ASGI runtime")

    seen_paths: list[Path] = []

    def fake_read_mcp_server_config(path: Path) -> dict[str, dict[str, str]]:
        seen_paths.append(path)
        return {}

    async def fake_assemble_agent_params(**_kwargs):
        return {"model": "fake"}

    monkeypatch.setattr(agent, "Path", ModulePath)
    monkeypatch.setattr(
        agent,
        "load_model_environment",
        lambda: ModelEnvironment(openai_api_key="openai", deepseek_api_key="deepseek"),
    )
    monkeypatch.setattr(agent, "read_mcp_server_config", fake_read_mcp_server_config)
    monkeypatch.setattr(agent, "assemble_agent_params", fake_assemble_agent_params)
    monkeypatch.setattr(agent, "create_deep_agent", lambda **params: {"params": params})
    monkeypatch.delenv("OPENDESIGN_MCP_SERVER_CONFIG_PATH", raising=False)

    result = await make_agent({})

    assert result == {"params": {"model": "fake"}}
    assert seen_paths == [Path("mcp-server-config.json")]
