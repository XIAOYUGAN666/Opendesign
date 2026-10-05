from importlib import import_module, util

import pytest


def test_tool_environment_is_owned_by_tools_parameter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module_name = "app.agent.params.tools.environment"
    assert util.find_spec(module_name) is not None
    environment_module = import_module(module_name)

    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    assert environment_module.load_tool_environment() == environment_module.ToolEnvironment()

    monkeypatch.setenv("TAVILY_API_KEY", "test-tavily")
    assert environment_module.load_tool_environment() == environment_module.ToolEnvironment(
        tavily_api_key="test-tavily"
    )


def test_app_has_no_parallel_settings_layer() -> None:
    assert util.find_spec("app.settings") is None
