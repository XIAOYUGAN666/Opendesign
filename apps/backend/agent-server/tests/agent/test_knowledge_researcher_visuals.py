from uuid import UUID

import pytest
from langchain.tools import ToolRuntime

from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    SafeSearchCorrelation,
    SearchQuery,
    SearchResult,
)
from app.agent.params.subagents.knowledge_researcher.state import ResearchToolContext
from app.agent.params.subagents.knowledge_researcher.tools import create_research_tools
from tests.fixtures.knowledge_subagent_agent import EVIDENCE


@pytest.mark.asyncio
async def test_search_exposes_visual_receipt_and_does_not_fetch_bytes():
    ref = {
        "canonicalRevisionId": str(EVIDENCE.locator.canonical_revision_id),
        "representationId": str(UUID(int=99)),
        "location": {"kind": "page", "physicalPage": 1},
        "mimeType": "image/png", "sha256": "a" * 64, "sizeBytes": 18,
    }

    class Api:
        async def search_context(self, context_id, request):
            hit = EVIDENCE.model_dump(by_alias=True, mode="json")
            return SearchResult.model_validate({
                "status": "ok", "hits": [{**hit, "visuals": [ref]}],
            })

        async def visual(self, *args):
            pytest.fail("tool response must not retrieve or serialize visual bytes")

    tool = create_research_tools(Api())[0]
    assert tool.coroutine is not None
    runtime = ToolRuntime(
        state={}, context=ResearchToolContext(UUID(int=1), SafeSearchCorrelation()),
        config={}, stream_writer=lambda _: None, tool_call_id="search", store=None,
    )
    content, artifact = await tool.coroutine(queries=[SearchQuery(text="figure")], runtime=runtime)
    assert artifact["visuals"][0]["representationId"] == ref["representationId"]
    assert "base64" not in content and "base64" not in str(artifact)
