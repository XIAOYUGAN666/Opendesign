from app.agent.mainline.mcp import missing_mcp_interrupt_value


def test_missing_mcp_interrupt_value_is_json_serializable() -> None:
    value = missing_mcp_interrupt_value("dlubal-rfem")
    assert value == {
        "type": "missing_mcp_server_config",
        "server": "dlubal-rfem",
        "required_action": "install_start_or_authorize_mcp_server",
        "resume_payload": {
            "transport": "http",
            "url": "http://127.0.0.1:<port>/mcp",
        },
    }
