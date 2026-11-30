from importlib import util

from src.agent.tools import environment as environment_module


def test_tool_environment_uses_independent_search_configuration():
    env = environment_module.load_tool_environment({"DEEPSEEK_API_KEY": "same-synthetic", "DEEPSEEK_SEARCH_API_KEY": "same-synthetic"})
    assert env.deepseek_search_api_key.get_secret_value() == "same-synthetic"
    assert environment_module.load_tool_environment({}).deepseek_search_api_key is None


def test_agent_has_no_parallel_settings_layer():
    assert util.find_spec("src.agent.settings") is None
