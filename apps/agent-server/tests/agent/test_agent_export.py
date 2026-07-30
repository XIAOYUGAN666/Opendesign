import importlib
import sys

import pytest

from app.agent.params.model import ModelEnvironment


def _import_agent_module(monkeypatch: pytest.MonkeyPatch):
    import app.agent.params as params
    import app.agent.params.model as model
    import deepagents

    calls: list[tuple[str, dict[str, object]]] = []

    def fake_assemble_agent_params(**kwargs: object) -> dict[str, object]:
        calls.append(("assemble", kwargs))
        return {"model": "fake"}

    def fake_create_deep_agent(**params: object) -> dict[str, object]:
        calls.append(("compile", params))
        return {"compiled_params": params}

    monkeypatch.setattr(params, "assemble_agent_params", fake_assemble_agent_params)
    monkeypatch.setattr(
        model,
        "load_model_environment",
        lambda: ModelEnvironment(openai_api_key="openai", deepseek_api_key="deepseek"),
    )
    monkeypatch.setattr(deepagents, "create_deep_agent", fake_create_deep_agent)
    monkeypatch.delitem(sys.modules, "app.agent.agent", raising=False)

    return importlib.import_module("app.agent.agent"), calls


def test_agent_is_compiled_once_when_its_module_loads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module, calls = _import_agent_module(monkeypatch)

    assert module.agent == {"compiled_params": {"model": "fake"}}
    assert [name for name, _ in calls] == ["assemble", "compile"]
    assert calls[0][1]["model_environment"] == ModelEnvironment(
        openai_api_key="openai",
        deepseek_api_key="deepseek",
    )
    assert calls[0][1]["logger"].name == "agent"
    assert importlib.import_module("app.agent.agent") is module
    assert len(calls) == 2
    assert not hasattr(module, "make_agent")


def test_agent_module_does_not_expose_custom_observability_shim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module, _ = _import_agent_module(monkeypatch)

    legacy_name = "".join(("configure_", "observability"))
    assert not hasattr(module, legacy_name)
