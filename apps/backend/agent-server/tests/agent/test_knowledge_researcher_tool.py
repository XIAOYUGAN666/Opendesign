import base64
from uuid import UUID

import pytest
from app.agent.params.subagents.knowledge_researcher.schemas import (
    KnowledgeSearchArtifact,
    KnowledgeSearchResponse,
    SafeEvidence,
    VisualPart,
)
from app.agent.params.subagents.knowledge_researcher.scope import (
    KnowledgeResearchContext,
)
from app.agent.params.subagents.knowledge_researcher.tools import (
    create_search_knowledge_tool,
)
from app.agent.params.subagents.knowledge_researcher.visuals import (
    private_visual_session,
)
from app.agent.params.subagents.knowledge_researcher.visuals import (
    visual_cache as cache,
)
from langchain.tools import ToolRuntime
from langchain_core.messages import ToolMessage


class FakeClient:
    def __init__(self) -> None:
        self.expected_snapshot_id: str | None = None

    async def search(
        self,
        *,
        query: str,
        scope: object,
        expected_snapshot_id: str | None,
        correlation: object,
    ) -> KnowledgeSearchResponse:
        self.expected_snapshot_id = expected_snapshot_id
        return KnowledgeSearchResponse(
            status="success",
            snapshot_id="a" * 64,
            resolved_knowledge_base_ids=(UUID(int=1),),
            evidence=(
                SafeEvidence(
                    evidence_key="key1",
                    knowledge_base_id=UUID(int=1),
                    knowledge_base_name="KB",
                    document_id=UUID(int=2),
                    document_name="Doc",
                    version_id=UUID(int=3),
                    point_id=UUID(int=4),
                    point_kind="text",
                    page_index=0,
                    excerpt="known",
                    retrieval_branches=("text_dense",),
                ),
            ),
            visual_parts=(),
            limitations=(),
            diagnostics={
                "candidateCount": 1,
                "returnedCount": 1,
                "snapshotAttemptCount": 1,
            },
        )


@pytest.mark.asyncio
async def test_only_query_is_model_visible_and_artifact_is_safe() -> None:
    client = FakeClient()
    tool = create_search_knowledge_tool(
        client=client, context=KnowledgeResearchContext()
    )
    assert set(tool.tool_call_schema.model_fields) == {"query"}
    assert "runtime" not in tool.tool_call_schema.model_fields
    runtime = ToolRuntime(
        state={"messages": []},
        context=None,
        config={},
        stream_writer=lambda _: None,
        tool_call_id="call-1",
        store=None,
    )
    assert tool.coroutine is not None
    result = await tool.coroutine(query=" question ", runtime=runtime)
    assert isinstance(result, tuple)
    content, artifact = result
    assert "a" * 64 not in content
    assert "known" in content
    assert isinstance(artifact, KnowledgeSearchArtifact)
    assert "dataBase64" not in artifact.model_dump_json(by_alias=True)
    assert client.expected_snapshot_id is None


@pytest.mark.asyncio
async def test_merged_evidence_shows_full_page_span_to_researcher() -> None:
    class MergedClient(FakeClient):
        async def search(self, **kwargs: object) -> KnowledgeSearchResponse:
            result = await super().search(**kwargs)
            evidence = result.evidence[0].model_copy(
                update={"page_index": 8, "page_range": (8, 9)}
            )
            return result.model_copy(update={"evidence": (evidence,)})

    tool = create_search_knowledge_tool(
        client=MergedClient(), context=KnowledgeResearchContext()
    )
    runtime = ToolRuntime(
        state={"messages": []},
        context=None,
        config={},
        stream_writer=lambda _: None,
        tool_call_id="call-merged",
        store=None,
    )
    assert tool.coroutine is not None

    content, _artifact = await tool.coroutine(query="table", runtime=runtime)

    assert "第 9 至 10 页" in content


@pytest.mark.asyncio
async def test_next_search_pins_snapshot_from_toolmessage_artifact() -> None:
    client = FakeClient()
    tool = create_search_knowledge_tool(
        client=client, context=KnowledgeResearchContext()
    )
    prior = ToolMessage(
        content="safe",
        name="search_knowledge",
        tool_call_id="call-1",
        artifact=KnowledgeSearchArtifact(snapshot_id="a" * 64).model_dump(mode="json"),
    )
    runtime = ToolRuntime(
        state={"messages": [prior]},
        context=None,
        config={},
        stream_writer=lambda _: None,
        tool_call_id="call-2",
        store=None,
    )
    await tool.ainvoke({"query": "second", "runtime": runtime})
    assert client.expected_snapshot_id == "a" * 64


@pytest.mark.asyncio
async def test_content_and_artifact_tool_call_keeps_the_artifact_out_of_content() -> (
    None
):
    client = FakeClient()
    tool = create_search_knowledge_tool(
        client=client, context=KnowledgeResearchContext()
    )
    runtime = ToolRuntime(
        state={"messages": []},
        context=None,
        config={},
        stream_writer=lambda _: None,
        tool_call_id="call-1",
        store=None,
    )
    result = await tool.ainvoke(
        {
            "name": "search_knowledge",
            "args": {"query": "question", "runtime": runtime},
            "id": "call-1",
            "type": "tool_call",
        }
    )
    assert isinstance(result, ToolMessage)
    assert "a" * 64 not in str(result.content)
    assert isinstance(result.artifact, KnowledgeSearchArtifact)
    assert "dataBase64" not in str(result.content)


@pytest.mark.asyncio
async def test_private_visual_response_never_enters_tool_message_or_shared_cache() -> (
    None
):
    sentinel = b"\x89PNG\r\n\x1a\nPRIVATE_VISUAL_SENTINEL"

    class VisualClient(FakeClient):
        async def search(self, **kwargs: object) -> KnowledgeSearchResponse:
            response = await super().search(**kwargs)
            item = response.evidence[0].model_copy(
                update={"mime_type": "image/png", "has_visual": True}
            )
            return response.model_copy(
                update={
                    "evidence": (item,),
                    "visual_parts": (
                        VisualPart.model_validate(
                            {
                                "evidenceKey": "key1",
                                "mimeType": "image/png",
                                "dataBase64": base64.b64encode(sentinel).decode(
                                    "ascii"
                                ),
                            }
                        ),
                    ),
                }
            )

    tool = create_search_knowledge_tool(
        client=VisualClient(), context=KnowledgeResearchContext()
    )
    runtime = ToolRuntime(
        state={"messages": []},
        context=None,
        config={},
        stream_writer=lambda _: None,
        tool_call_id="call-visual",
        store=None,
    )
    with private_visual_session():
        message = await tool.ainvoke(
            {
                "name": "search_knowledge",
                "args": {"query": "visual", "runtime": runtime},
                "id": "call-visual",
                "type": "tool_call",
            }
        )
        assert cache.peek("call-visual")
    assert isinstance(message, ToolMessage)
    assert "PRIVATE_VISUAL_SENTINEL" not in str(message)
    assert base64.b64encode(sentinel).decode("ascii") not in str(message)
    assert not cache._by_tool_call


def test_snapshot_scope_rejects_mixed_and_malformed_artifacts():
    from app.agent.params.subagents.knowledge_researcher.client import (
        KnowledgeSearchClientError,
    )
    from app.agent.params.subagents.knowledge_researcher.middleware import (
        search_artifacts,
    )

    def result(snapshot, **kwargs):
        return ToolMessage(
            content="safe",
            name="search_knowledge",
            tool_call_id=snapshot[0],
            artifact=KnowledgeSearchArtifact(snapshot_id=snapshot),
            **kwargs,
        )

    with pytest.raises(KnowledgeSearchClientError):
        search_artifacts([result("a" * 64), result("b" * 64)])
    with pytest.raises(KnowledgeSearchClientError):
        search_artifacts(
            [
                ToolMessage(
                    content="safe",
                    name="search_knowledge",
                    tool_call_id="bad",
                    artifact={"sources": []},
                )
            ]
        )
    assert (
        len(search_artifacts([result("a" * 64), result("b" * 64, status="error")])) == 1
    )
