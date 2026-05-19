import asyncio

import pytest

from app.tools.gateway import TOOL_GATEWAY, ToolGateway, ToolGatewayError


def test_local_rfem_tool_execution_ok():
    result = asyncio.run(
        TOOL_GATEWAY.execute(
            server="local_rfem",
            tool="analyze_beam",
            args={
                "span_m": 6.0,
                "load_kn_per_m": 8.0,
                "section_width_mm": 120.0,
                "section_height_mm": 300.0,
            },
            mcp_servers={},
        )
    )
    assert result["status"] == "ok"
    assert result["tool"] == "analyze_beam"
    assert result["data"]["max_bending_moment_kn_m"] > 0


def test_local_tool_invalid_input_raises_value_error():
    with pytest.raises(ValueError):
        asyncio.run(
            TOOL_GATEWAY.execute(
                server="local_rfem",
                tool="analyze_beam",
                args={
                    "span_m": 0,
                    "load_kn_per_m": 8.0,
                    "section_width_mm": 120.0,
                    "section_height_mm": 300.0,
                },
                mcp_servers={},
            )
        )


def test_remote_server_missing_config_raises_gateway_error():
    with pytest.raises(ToolGatewayError):
        asyncio.run(
            TOOL_GATEWAY.execute(
                server="remote_any",
                tool="do_work",
                args={},
                mcp_servers={},
            )
        )


def test_remote_server_disabled_raises_gateway_error():
    with pytest.raises(ToolGatewayError):
        asyncio.run(
            TOOL_GATEWAY.execute(
                server="remote_disabled",
                tool="do_work",
                args={},
                mcp_servers={
                    "remote_disabled": {
                        "enabled": False,
                        "transport": "streamable_http",
                        "url": "http://127.0.0.1:18000/mcp",
                    }
                },
            )
        )


def test_gateway_uses_per_server_retry_config():
    gateway = ToolGateway(retries=0, timeout_seconds=0.1)
    state = {"count": 0}

    async def fake_remote(**kwargs):
        state["count"] += 1
        if state["count"] < 3:
            raise RuntimeError("temporary")
        return {"ok": True}

    gateway._execute_remote = fake_remote  # type: ignore[method-assign]

    result = asyncio.run(
        gateway.execute(
            server="remote_a",
            tool="do_work",
            args={},
            mcp_servers={
                "remote_a": {
                    "enabled": True,
                    "retries": 2,
                    "timeout_seconds": 1,
                    "backoff_seconds": 0,
                    "transport": "streamable_http",
                    "url": "http://127.0.0.1:18000/mcp",
                }
            },
        )
    )

    assert result["status"] == "ok"
    assert state["count"] == 3


def test_gateway_build_client_servers_strips_control_fields():
    gateway = ToolGateway()
    client_servers = gateway._build_client_servers(
        {
            "remote_a": {
                "enabled": True,
                "retries": 3,
                "timeout_seconds": 5,
                "backoff_seconds": 0.1,
                "transport": "streamable_http",
                "url": "http://127.0.0.1:18000/mcp",
                "headers": {"Authorization": "Bearer x"},
                "tool": "tavily_search",
                "tool_args": {"max_results": 3},
            },
            "remote_b": {
                "enabled": False,
                "transport": "streamable_http",
                "url": "http://127.0.0.1:18001/mcp",
            },
        }
    )

    assert set(client_servers.keys()) == {"remote_a"}
    assert "enabled" not in client_servers["remote_a"]
    assert "retries" not in client_servers["remote_a"]
    assert "tool" not in client_servers["remote_a"]
    assert "tool_args" not in client_servers["remote_a"]
    assert client_servers["remote_a"]["headers"]["Authorization"] == "Bearer x"


def test_gateway_accepts_hyphen_or_underscore_tool_aliases():
    gateway = ToolGateway()

    assert "tavily_search" in gateway._candidate_tool_names("tavily-search")
    assert "tavily-search" in gateway._candidate_tool_names("tavily_search")
