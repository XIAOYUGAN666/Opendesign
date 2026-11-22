"""Track the delegated evidence questions inside the investigation graph."""

from langchain.tools import ToolRuntime, tool
from langchain_core.messages import ToolMessage
from langgraph.types import Command

from app.agent.params.subagents.knowledge_researcher.schemas import ResearchItem
from app.agent.params.subagents.knowledge_researcher.state import ResearchRun


def valid_plan(items: list[ResearchItem]) -> bool:
    pending = {item.item_id: set(item.depends_on) for item in items}
    if len(pending) != len(items):
        return False
    while pending:
        ready = {item_id for item_id, dependencies in pending.items() if not dependencies}
        if not ready:
            return False
        pending = {
            item_id: dependencies - ready
            for item_id, dependencies in pending.items()
            if item_id not in ready
        }
    return True


@tool
async def update_research_plan(
    items: list[ResearchItem], runtime: ToolRuntime[ResearchRun]
) -> Command | dict:
    """登记当前委派的待证事项、优先级和依赖。整个调查使用同一组事项标识。"""
    if not 1 <= len(items) <= 24 or not valid_plan(items):
        return {"status": "invalid_plan"}
    prior = ResearchRun.plan(runtime.state)
    by_id = {item.item_id: item for item in items}
    if any(by_id.get(item.item_id) != item for item in prior):
        return {"status": "keep_existing_items"}
    return Command(update={
        "research_items": tuple(item.model_dump(mode="json") for item in items),
        "messages": [ToolMessage(
            content="已登记待证事项。调研工具使用 item_id 关联当前事项。",
            tool_call_id=runtime.tool_call_id,
        )],
    })
