from langgraph.runtime import Runtime

from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.middleware.missing_mcp_config import missing_mcp_interrupt_value


def test_missing_mcp_interrupt_value_is_json_serializable() -> None:
    value = missing_mcp_interrupt_value("dlubal-rfem-mcp_server")
    assert value == {
        "type": "missing_mcp_server_config",
        "server": "dlubal-rfem-mcp_server",
        "required_action": "install_start_or_authorize_mcp_server",
        "resume_payload": {
            "transport": "http",
            "url": "http://127.0.0.1:<port>/mcp",
        },
    }


def test_missing_mcp_middleware_interrupts_for_enabled_server_without_config(
    monkeypatch,
) -> None:
    from app.agent.params.middleware import missing_mcp_config

    interrupted: list[dict[str, object]] = []

    def fake_interrupt(value: dict[str, object]) -> None:
        interrupted.append(value)

    monkeypatch.setattr(missing_mcp_config, "interrupt", fake_interrupt)
    middleware = missing_mcp_config.MissingMcpServerConfigMiddleware(configured_servers={"other"})
    runtime = Runtime(
        context=AgentRuntimeContext(enabled_mcp_servers=("dlubal-rfem-mcp_server",))
    )

    result = middleware.before_agent({}, runtime)

    assert result is None
    assert interrupted == [missing_mcp_interrupt_value("dlubal-rfem-mcp_server")]
