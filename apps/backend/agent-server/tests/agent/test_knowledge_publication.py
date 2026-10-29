"""Native parent task returns readable text without a citation publication protocol."""

import pytest
from langchain_core.messages import HumanMessage, ToolMessage

from tests.fixtures.knowledge_subagent_agent import agent


@pytest.mark.asyncio
async def test_parent_preserves_text_without_sources_ui():
    state = await agent.ainvoke({"messages": [HumanMessage(content="知识库成功")]})
    task = next(
        m for m in state["messages"] if isinstance(m, ToolMessage) and m.name == "task"
    )
    assert task.content == "合成跨度为 12 米。"
    assert "12 米" in state["messages"][-1].text
    assert not task.artifact
    assert not any(item["name"] == "sources" for item in state.get("ui", []))
    assert "structured_response" not in state
