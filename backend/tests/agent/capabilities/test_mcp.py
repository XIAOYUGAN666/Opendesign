from app.agent.capabilities.mcp import build_mcp_control_tools, parse_mcp_tool_name
from app.platform.config import SETTINGS


def test_parse_mcp_tool_name_returns_connector_and_tool_name():
    assert parse_mcp_tool_name("mcp__rfem__get_model") == ("rfem", "get_model")
    assert parse_mcp_tool_name("get_model") is None


def test_mcp_control_tools_are_not_model_callable_in_chat_runtime():
    assert build_mcp_control_tools(SETTINGS) == []
