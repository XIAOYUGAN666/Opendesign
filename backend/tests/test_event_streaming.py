from __future__ import annotations

import asyncio
import warnings

from langchain_core.messages import HumanMessage

from app.agent.graph import _build_graph
from app.runtime.config import SETTINGS


def test_explicit_graph_exposes_event_streaming_typed_projections():
    async def run_stream() -> tuple[bool, bool, bool, bool, set[str]]:
        graph = _build_graph([], settings=SETTINGS)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            stream = await graph.astream_events(
                {
                    "messages": [HumanMessage(content="你好")],
                    "dlubal_knowledge_enabled": True,
                    "mcp_enabled_servers": [],
                },
                {"configurable": {"thread_id": "event-streaming-test"}},
                version="v3",
            )
            methods: set[str] = set()
            async for event in stream:
                method = event.get("method")
                if method:
                    methods.add(method)
        return (
            hasattr(stream, "messages"),
            hasattr(stream, "values"),
            hasattr(stream, "output"),
            hasattr(stream, "interrupts"),
            methods,
        )

    has_messages, has_values, has_output, has_interrupts, methods = asyncio.run(run_stream())

    assert has_messages
    assert has_values
    assert has_output
    assert has_interrupts
    assert {"messages", "values"}.issubset(methods)
