from __future__ import annotations

from typing import Any

from app.runtime.agent_runtime import AGENT_RUNTIME, AgentExecutionResult, AgentToolCall


def install_fake_agent_runtime(monkeypatch, *, fail_times: int = 0) -> dict[str, int]:
    state = {"count": 0}

    async def fake_execute(
        *,
        model: str,
        mcp_servers: dict[str, dict[str, Any]],
        messages: list[dict[str, str]],
        thread_id: str,
    ) -> AgentExecutionResult:
        del model, mcp_servers, thread_id
        state["count"] += 1
        if state["count"] <= fail_times:
            raise TimeoutError("transient timeout")

        content = "\n\n".join(item["content"] for item in messages if item.get("role") == "user")
        return AgentExecutionResult(
            final_answer=content,
            citations=[
                {
                    "citation_id": f"ct_fake_{state['count']}",
                    "source_type": "mock_tool",
                    "source_ref": f"mock://agent/source-{state['count']}",
                    "snippet": content[:120],
                    "confidence": 0.8,
                }
            ],
            tool_calls=[
                AgentToolCall(
                    tool_call_id=f"tc_fake_{state['count']}",
                    tool_name="mock_tool",
                    input_digest=content[:120],
                    output_digest="mock tool completed",
                )
            ],
        )

    monkeypatch.setattr(AGENT_RUNTIME, "execute", fake_execute)
    return state
