from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.tools.mcp_remote_adapter import WEB_RESEARCH_ADAPTER


@dataclass(slots=True)
class GraphExecutionResult:
    final_answer: str
    citations: list[dict[str, Any]]
    tool_result: dict[str, Any]


class GraphRuntime:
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
        del thread_id

        # minimal planning node: derive a focused search query from user message
        latest_message = message.strip() or "general design research"
        context_text = conversation_context.strip()
        if context_text:
            query = f"history:\n{context_text}\nlatest: {latest_message}"
        else:
            query = latest_message

        # tool_call node: execute web_research via unified remote adapter
        tool_result = await WEB_RESEARCH_ADAPTER.web_research(
            query=query,
            trace_id=trace_id,
            run_id=run_id,
            mcp_servers=mcp_servers,
        )

        # synthesis node: produce final answer and normalized citations
        citations: list[dict[str, Any]] = []
        for index, item in enumerate(tool_result.get("items", []), start=1):
            if not isinstance(item, dict):
                continue
            citations.append(
                {
                    "citation_id": f"ct_{run_id}_{index}",
                    "source_type": "web_research",
                    "source_ref": str(item.get("source_ref", f"result://{index}")),
                    "snippet": str(item.get("snippet", "")),
                    "confidence": 0.8,
                }
            )

        summary_parts = [part.get("snippet", "") for part in citations[:2] if isinstance(part, dict)]
        if summary_parts:
            final_answer = "；".join(summary_parts)
        else:
            final_answer = "已完成检索，但没有可用摘要。"

        return GraphExecutionResult(final_answer=final_answer, citations=citations, tool_result=tool_result)


GRAPH_RUNTIME = GraphRuntime()
