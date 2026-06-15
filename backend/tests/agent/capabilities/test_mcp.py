from app.agent.capabilities.mcp import parse_mcp_tool_name


def test_parse_mcp_tool_name_returns_connector_and_tool_name():
    assert parse_mcp_tool_name("mcp__rfem__get_model") == ("rfem", "get_model")
    assert parse_mcp_tool_name("get_model") is None
