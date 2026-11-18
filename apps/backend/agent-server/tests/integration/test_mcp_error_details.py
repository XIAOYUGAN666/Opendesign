from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from langchain_core.tools import ToolException
from mcp.types import CallToolResult, TextContent

from app.agent.plugin_runtime.admission import tools
from app.agent.plugin_runtime.errors import PluginRuntimeError
from app.agent.tool_error import safe_tool_error_text


def test_tool_diagnostic_removes_quoted_secrets_and_windows_paths():
    source = (
        'Rejected upstream JSON: {"password":"fixture-password","access_token":"fixture-token"}\n'
        'Authorization: Basic Zm9vOmJhcg==\n'
        'Cookie: session=one; device=two\n'
        'Cannot open C:/Users/Jane Doe/client model.rf6'
    )
    safe = safe_tool_error_text(source)
    assert safe == (
        'Rejected upstream JSON: {"password":[REDACTED],"access_token":[REDACTED]}\n'
        'Authorization: [REDACTED]\n'
        'Cookie: [REDACTED]\n'
        'Cannot open [REDACTED]'
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("state", [None, "unknown", "running"])
async def test_failed_mcp_response_preserves_safe_text_and_outcome(monkeypatch, state):
    descriptor = SimpleNamespace(output_schema={
        "oneOf": [{"$ref": "#/$defs/Failure"}],
        "$defs": {"Failure": {
            "properties": {"error": {"type": "string"}, "state": {"type": "string"}},
        }},
    })
    class Binding:
        plugin_id = "fixture@official"
        server = "fixture"

    binding = Binding()
    current = SimpleNamespace(fingerprint="digest", descriptor=descriptor)
    session = SimpleNamespace(
        read_thread_status=lambda _: {binding: {"ready": True, "tools": {"read": current}}},
        call=AsyncMock(return_value=CallToolResult(
            isError=True,
            content=[
                TextContent(type="text", text="First line\nSecond line"),
                TextContent(type="text", text="Authorization: Bearer fixture-secret"),
            ],
            structuredContent={"state": state, "error": "SDK details"} if state else None,
        )),
    )
    runtime = SimpleNamespace(sessions=session, preferences=SimpleNamespace(
        read=lambda: SimpleNamespace(values={}),
    ))
    monkeypatch.setattr(tools, "binding_is_current", lambda *_: True)
    call = tools._guard(runtime, SimpleNamespace(thread_id="thread"), binding, "read", "digest")

    with pytest.raises(PluginRuntimeError if state else ToolException) as caught:
        await call()
    assert caught.value.diagnostic.outcome == ("unknown" if state else "failed")
    assert caught.value.diagnostic.details[:2] == [
        "First line\nSecond line", "Authorization: [REDACTED]",
    ]
    if state:
        assert caught.value.diagnostic.details[-1] == "SDK details"
