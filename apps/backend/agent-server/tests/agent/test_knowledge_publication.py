"""Native task carries the same verified packet used to form the parent answer."""

import pytest
from langchain_core.messages import HumanMessage, ToolMessage

from app.agent.params.subagents.knowledge_researcher.schemas import KnowledgeDelivery
from tests.fixtures.knowledge_subagent_agent import agent


@pytest.mark.asyncio
async def test_parent_preserves_the_verified_native_task_packet():
    state = await agent.ainvoke({"messages": [HumanMessage(content="知识库成功")]})
    task = next(
        m for m in state["messages"] if isinstance(m, ToolMessage) and m.name == "task"
    )
    context = KnowledgeDelivery.model_validate_json(task.content)
    assert context.outcome == "complete" and context.items[0].claim == "合成跨度为 12 米。"
    assert context.citations[0].locations[0].physical_page == 1
    assert "12 米" in state["messages"][-1].text
    assert not task.artifact
    assert not any(item["name"] == "sources" for item in state.get("ui", []))
    assert "structured_response" not in state
