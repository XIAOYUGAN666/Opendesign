from app.agent.middleware.tool_error_policy import classify_tool_error


def test_classify_ssl_error_as_network_error() -> None:
    error = RuntimeError("SSL: UNEXPECTED_EOF_WHILE_READING")

    assert classify_tool_error(error) == "network_error"
