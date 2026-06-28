from langgraph.runtime import Runtime

from app.agent.mainline.mcp import missing_mcp_interrupt_value
from app.agent.mainline.schemas import MainlineRuntimeContext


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


def test_missing_mcp_middleware_interrupts_for_enabled_server_without_config(
    monkeypatch,
) -> None:
    from app.agent.mainline import mcp

    interrupted: list[dict[str, object]] = []

    def fake_interrupt(value: dict[str, object]) -> None:
        interrupted.append(value)

    monkeypatch.setattr(mcp, "interrupt", fake_interrupt)
    middleware = mcp.MissingMcpServerConfigMiddleware(configured_servers={"other"})
    runtime = Runtime(
        context=MainlineRuntimeContext(enabled_mcp_servers=("dlubal-rfem",))
    )

    result = middleware.before_agent({}, runtime)

    assert result is None
    assert interrupted == [missing_mcp_interrupt_value("dlubal-rfem")]
