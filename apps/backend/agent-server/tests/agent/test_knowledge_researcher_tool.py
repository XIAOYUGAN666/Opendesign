from uuid import UUID

import pytest
from langchain.tools import ToolRuntime
from pydantic import ValidationError

from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    SafeSearchCorrelation,
    SearchQuery,
)
from app.agent.params.subagents.knowledge_researcher.state import ResearchToolContext
from app.agent.params.subagents.knowledge_researcher.tools import create_research_tools
from tests.fixtures.knowledge_subagent_agent import SyntheticSearchClient


def test_three_tools_exclude_context_and_scope_from_model_schema():
    tools = create_research_tools(SyntheticSearchClient())
    assert {tool.name for tool in tools} == {
        "search_knowledge", "read_knowledge", "browse_knowledge",
    }
    for tool in tools:
        assert not {"runtime", "scope", "context_id", "image"} & set(tool.tool_call_schema.model_fields)
    with pytest.raises(ValidationError):
        tools[0].tool_call_schema.model_validate({
            "queries": [{"text": "known", "scope": {"kind": "all_active_global"}}],
        })


@pytest.mark.asyncio
async def test_search_has_only_safe_receipts_in_artifact():
    correlation = SafeSearchCorrelation.model_validate({
        "threadId": "thread", "runId": "run", "taskToolCallId": "task",
    })
    client = SyntheticSearchClient()
    tool = create_research_tools(client)[0]
    assert tool.coroutine is not None
    context = ResearchToolContext(UUID(int=10), correlation)
    runtime = ToolRuntime(
        state={}, context=context, config={}, stream_writer=lambda _: None,
        tool_call_id="search", store=None,
    )
    text, artifact = await tool.coroutine(queries=[SearchQuery(text="known")], runtime=runtime)
    assert "合成跨度为 12 米" in text
    assert len(artifact["locators"]) == 1
    assert set(artifact) == {"locators", "visuals", "outcome", "source_text"}
    assert artifact["visuals"] == []
