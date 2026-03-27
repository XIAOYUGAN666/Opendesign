from __future__ import annotations

from dataclasses import dataclass
from typing import Any, AsyncIterator, Callable

from app.runtime.config import SETTINGS
from app.runtime.context import RunContext
from app.runtime.graph_registry import REGISTRY
from app.telemetry.events import build_event


@dataclass(slots=True)
class ExecutionRequest:
    session_id: str
    user_input: str
    graph_id: str
    model: str
    tool_calls: list[dict[str, Any]]
    trace_id: str
    run_id: str
    thread_id: str | None = None


class GraphOrchestrator:
    async def stream(
        self,
        request: ExecutionRequest,
        *,
        should_abort: Callable[[], bool] | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        graph = REGISTRY.get_graph(request.graph_id)

        run_context = RunContext(
            session_id=request.session_id,
            thread_id=request.thread_id or request.session_id,
            graph_id=request.graph_id,
            model=request.model,
            trace_id=request.trace_id,
            mcp_servers=SETTINGS.mcp_servers,
            tool_calls=request.tool_calls,
        )

        config = {"configurable": run_context.to_configurable()}
        inputs = {
            "input_text": request.user_input,
            "messages": [{"role": "user", "content": request.user_input}],
            "tool_results": [],
            "errors": [],
        }

        final_response = ""
        async for chunk in graph.astream(inputs, config=config, stream_mode="updates"):
            if should_abort and should_abort():
                yield build_event(
                    event_type="aborted",
                    run_id=request.run_id,
                    payload={"reason": "user_requested"},
                )
                return

            payload = _normalize_updates_chunk(chunk)
            yield build_event(event_type="updates", run_id=request.run_id, payload=payload)

            for node_update in payload.values():
                if isinstance(node_update, dict) and "final_response" in node_update:
                    final_response = str(node_update["final_response"])

        yield build_event(
            event_type="final",
            run_id=request.run_id,
            payload={
                "final_response": final_response,
                "graph_id": request.graph_id,
                "model": request.model,
            },
        )


def _normalize_updates_chunk(chunk: Any) -> dict[str, Any]:
    if isinstance(chunk, dict):
        return chunk
    if isinstance(chunk, tuple) and len(chunk) == 2 and isinstance(chunk[1], dict):
        return chunk[1]
    return {"raw": chunk}


ORCHESTRATOR = GraphOrchestrator()
