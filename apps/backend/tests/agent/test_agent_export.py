import importlib
import sys
from types import SimpleNamespace

import pytest

from src.agent.models import ModelEnvironment


def _import_agent_module(monkeypatch: pytest.MonkeyPatch):
    import src.agent.graphs as params
    import src.agent.models as model
    import deepagents

    calls: list[tuple[str, dict[str, object]]] = []

    def fake_assemble_agent_params(**kwargs: object) -> dict[str, object]:
        calls.append(("assemble", kwargs))
        return {"model": "fake", "middleware": []}

    def fake_create_deep_agent(**params: object):
        calls.append(("compile", params))
        def with_config(config):
            calls.append(("config", config))
            return {"compiled_params": params, "config": config}
        return SimpleNamespace(with_config=with_config)

    monkeypatch.setattr(params, "assemble_agent_params", fake_assemble_agent_params)
    monkeypatch.setattr(
        model,
        "load_model_environment",
        lambda: ModelEnvironment(openai_api_key="openai", deepseek_api_key="deepseek"),
    )
    monkeypatch.setattr(deepagents, "create_deep_agent", fake_create_deep_agent)
    monkeypatch.delitem(sys.modules, "src.agent.graphs.main", raising=False)
    monkeypatch.delitem(sys.modules, "src.agent.graphs.composition", raising=False)

    module = importlib.import_module("src.agent.graphs.main")
    from src.agent.runtime.inspection import InspectionGraphCache

    monkeypatch.setitem(
        module.get_inspection_graph.__globals__, "_cache", InspectionGraphCache()
    )
    return module, calls


def test_agent_module_exports_a_runtime_factory_without_compiling_on_import(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module, calls = _import_agent_module(monkeypatch)

    assert callable(module.agent)
    assert calls == []
    assert importlib.import_module("src.agent.graphs.main") is module
    assert not hasattr(module, "make_agent")


@pytest.mark.asyncio
async def test_agent_factory_compiles_the_introspection_graph_only_when_entered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module, calls = _import_agent_module(monkeypatch)

    async with module.agent({"configurable": {}}, SimpleNamespace(execution_runtime=None)) as graph:
        assert graph["config"] == {"max_concurrency": 3}
        assert graph["compiled_params"]["model"] == "fake"
        assert [type(item).__name__ for item in graph["compiled_params"]["middleware"]] == ["WorkspaceSessionMiddleware"]

    assert [name for name, _ in calls] == ["assemble", "compile", "config"]
    assert calls[0][1]["model_environment"] == ModelEnvironment(
        openai_api_key="inspection-only",
        deepseek_api_key="inspection-only",
    )
    assert calls[0][1]["logger"].name == "agent"
    assert calls[0][1]["backend"] is None
    assert calls[0][1]["workspace_execution"] is True


def test_agent_module_does_not_expose_custom_observability_shim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module, _ = _import_agent_module(monkeypatch)

    legacy_name = "".join(("configure_", "observability"))
    assert not hasattr(module, legacy_name)
