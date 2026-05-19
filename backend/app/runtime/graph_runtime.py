from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, NotRequired, TypedDict

from langgraph.graph import END, START, StateGraph

from app.runtime.agent_runtime import AGENT_RUNTIME, AgentToolCall
from app.runtime.config import SETTINGS
from app.state.checkpointer import get_async_checkpointer


@dataclass(slots=True)
class GraphExecutionResult:
    final_answer: str
    citations: list[dict[str, Any]] = field(default_factory=list)
    tool_calls: list[AgentToolCall] = field(default_factory=list)


class ChatGraphState(TypedDict):
    thread_id: str
    run_id: str
    trace_id: str
    message: str
    conversation_context: str
    mcp_servers: dict[str, dict[str, Any]]
    final_answer: NotRequired[str]
    citations: NotRequired[list[dict[str, Any]]]
    tool_calls: NotRequired[list[AgentToolCall]]


def _build_agent_messages(state: ChatGraphState) -> list[dict[str, str]]:
    content = "\n\n".join(
        [
            f"会话上下文：\n{state['conversation_context'] or '无'}",
            f"用户最新问题：\n{state['message']}",
        ]
    )
    return [{"role": "user", "content": content}]


async def _run_agent_turn(state: ChatGraphState) -> dict[str, Any]:
    result = await AGENT_RUNTIME.execute(
        model=SETTINGS.default_model,
        mcp_servers=state["mcp_servers"],
        messages=_build_agent_messages(state),
        thread_id=state["thread_id"],
    )
    return {
        "final_answer": result.final_answer,
        "citations": result.citations,
        "tool_calls": result.tool_calls,
    }


async def build_chat_graph():
    builder = StateGraph(ChatGraphState)
    builder.add_node("agent_turn", _run_agent_turn)
    builder.add_edge(START, "agent_turn")
    builder.add_edge("agent_turn", END)
    return builder.compile(checkpointer=await get_async_checkpointer())


class GraphRuntime:
    def __init__(self) -> None:
        self._graph: Any | None = None

    async def _get_graph(self) -> Any:
        if self._graph is None:
            self._graph = await build_chat_graph()
        return self._graph

    async def execute(
        self,
        *,
        thread_id: str,
        run_id: str,
        trace_id: str,
        message: str,
        conversation_context: str,
        mcp_servers: dict[str, dict[str, Any]],
    ) -> GraphExecutionResult:
        state: ChatGraphState = {
            "thread_id": thread_id,
            "run_id": run_id,
            "trace_id": trace_id,
            "message": message,
            "conversation_context": conversation_context,
            "mcp_servers": mcp_servers,
        }
        config = {"configurable": {"thread_id": thread_id}}
        graph = await self._get_graph()
        result = await graph.ainvoke(state, config=config)

        citations = result.get("citations", [])
        if not isinstance(citations, list):
            citations = []
        tool_calls = result.get("tool_calls", [])
        if not isinstance(tool_calls, list):
            tool_calls = []

        return GraphExecutionResult(
            final_answer=str(result.get("final_answer") or ""),
            citations=citations,
            tool_calls=tool_calls,
        )


GRAPH_RUNTIME = GraphRuntime()
