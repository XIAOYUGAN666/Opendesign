from importlib.util import find_spec


def test_search_client_has_no_legacy_fallback():
    from app.agent.params.tools.environment import ToolEnvironment, load_tool_environment
    assert not hasattr(ToolEnvironment(), "tavily_api_key")
    assert load_tool_environment({"TAVILY_API_KEY": "synthetic"}).deepseek_search_api_key is None
    assert find_spec("app.agent.params.tools.native") is None
