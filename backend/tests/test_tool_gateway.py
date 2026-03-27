import asyncio

import pytest

from app.tools.gateway import TOOL_GATEWAY, ToolGatewayError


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
