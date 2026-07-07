import inspect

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
async def test_make_agent_delegates_to_param_assembly(monkeypatch: pytest.MonkeyPatch) -> None:
    seen_kwargs: list[dict[str, object]] = []

    async def fake_assemble_agent_params(**_kwargs):
        seen_kwargs.append(_kwargs)
        return {"model": "fake"}

    monkeypatch.setattr(
        agent,
        "load_model_environment",
        lambda: ModelEnvironment(openai_api_key="openai", deepseek_api_key="deepseek"),
    )
    monkeypatch.setattr(agent, "assemble_agent_params", fake_assemble_agent_params)
    monkeypatch.setattr(agent, "create_deep_agent", lambda **params: {"params": params})

    result = await make_agent({})

    assert result == {"params": {"model": "fake"}}
    assert len(seen_kwargs) == 1
    assert seen_kwargs[0]["model_environment"] == ModelEnvironment(
        openai_api_key="openai",
        deepseek_api_key="deepseek",
    )
    assert seen_kwargs[0]["logger"].name == "agent"
