from __future__ import annotations

from app.tools.frontend.registry import create_frontend_tools


def test_frontend_get_selection_interrupts_with_headless_tool_payload(monkeypatch) -> None:
    payloads = []

    def fake_interrupt(payload):
        payloads.append(payload)
        return {"text": "selected text"}

    monkeypatch.setattr("app.tools.frontend.registry.interrupt", fake_interrupt)

    tools = create_frontend_tools(enabled_names={"frontend_get_selection"})
    tool = tools[0]
    result = tool.invoke(
        {
            "type": "tool_call",
            "name": "frontend_get_selection",
            "args": {},
            "id": "call_123",
        }
    )

    assert result.content == '{"text": "selected text"}'
    assert result.tool_call_id == "call_123"
    assert payloads == [
        {
            "type": "tool",
            "tool_call": {
                "id": "call_123",
                "name": "frontend_get_selection",
                "args": {},
            },
        }
    ]


def test_frontend_tools_filter_by_enabled_names() -> None:
    assert create_frontend_tools(enabled_names=set()) == []
