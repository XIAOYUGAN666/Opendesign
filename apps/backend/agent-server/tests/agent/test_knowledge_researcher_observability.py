"""Safe trace hierarchy checks on the pinned parent/task/child path."""

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import HumanMessage
import pytest
from langsmith.run_helpers import get_tracing_context

from tests.fixtures.knowledge_subagent_agent import agent


@pytest.mark.asyncio
async def test_text_only_task_and_child_keep_official_trace_hierarchy_tags() -> None:
    tags: list[tuple[str, ...]] = []
    metadata: list[dict] = []
    context_metadata: list[dict] = []
    tool_names: list[str] = []

    class TraceCapture(BaseCallbackHandler):
        def on_chain_start(self, serialized, inputs, **kwargs):
            tags.append(tuple(kwargs.get("tags") or ()))
            metadata.append(dict(kwargs.get("metadata") or {}))
            context_metadata.append(dict(get_tracing_context().get("metadata") or {}))

        def on_tool_start(self, serialized, input_str, **kwargs):
            tool_names.append(str(serialized.get("name", "")))
            tags.append(tuple(kwargs.get("tags") or ()))
            metadata.append(dict(kwargs.get("metadata") or {}))
            context_metadata.append(dict(get_tracing_context().get("metadata") or {}))

    await agent.ainvoke(
        {"messages": [HumanMessage(content="知识库成功", id="trace-fixture")]},
        config={"callbacks": [TraceCapture()]},
    )
    assert metadata
    assert any(item.get("lc_agent_name") == "knowledge-researcher" for item in metadata), metadata
    assert any(item.get("ls_agent_type") == "subagent" for item in context_metadata)
    assert "task" in tool_names
    assert "search_knowledge" in tool_names
    assert all("PRIVATE_VISUAL_SENTINEL" not in str(item) for item in metadata)
