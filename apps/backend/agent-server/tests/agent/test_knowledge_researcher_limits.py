import asyncio
import time
from types import SimpleNamespace
from uuid import UUID

import pytest
from app.agent.params.subagents.knowledge_researcher.client import (
    KnowledgeSearchClientError,
)
from app.agent.params.subagents.knowledge_researcher.middleware import (
    KnowledgeDeadlineMiddleware,
    create_knowledge_middleware,
)
from app.agent.params.subagents.knowledge_researcher.schemas import (
    KnowledgeSearchArtifact,
    KnowledgeSearchResponse,
    SafeEvidence,
)
from app.agent.params.subagents.knowledge_researcher.scope import (
    KnowledgeResearchContext,
)
from app.agent.params.subagents.knowledge_researcher.tools import (
    create_search_knowledge_tool,
)
from langchain.tools import ToolRuntime
from langchain_core.messages import AIMessage, ToolMessage


class FlakyClient:
    def __init__(self, codes: tuple[str, ...]) -> None:
        self.codes = list(codes)
        self.calls = 0

    async def search(self, **kwargs: object) -> KnowledgeSearchResponse:
        self.calls += 1
        if self.codes:
            raise KnowledgeSearchClientError(self.codes.pop(0))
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
                    excerpt="known",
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


def runtime() -> ToolRuntime:
    return ToolRuntime(
        state={"messages": []},
        context=None,
        config={},
        stream_writer=lambda _: None,
        tool_call_id="call-1",
        store=None,
    )


@pytest.mark.asyncio
async def test_only_allowlisted_transient_failure_gets_one_physical_retry() -> None:
    client = FlakyClient(("qdrant_unavailable",))
    tool = create_search_knowledge_tool(
        client=client, context=KnowledgeResearchContext()
    )
    assert tool.coroutine is not None
    await tool.coroutine(query="question", runtime=runtime())
    assert client.calls == 2


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "code",
    ["knowledge_scope_invalid", "qdrant_schema_mismatch", "invalid_visual_asset"],
)
async def test_non_transient_failure_never_retries(code: str) -> None:
    client = FlakyClient((code,))
    tool = create_search_knowledge_tool(
        client=client, context=KnowledgeResearchContext()
    )
    assert tool.coroutine is not None
    with pytest.raises(KnowledgeSearchClientError) as caught:
        await tool.coroutine(query="question", runtime=runtime())
    assert caught.value.code == code
    assert client.calls == 1


@pytest.mark.asyncio
async def test_transient_exhaustion_is_bounded_to_two_physical_calls() -> None:
    client = FlakyClient(("embedding_unavailable", "embedding_unavailable"))
    tool = create_search_knowledge_tool(
        client=client, context=KnowledgeResearchContext()
    )
    assert tool.coroutine is not None
    with pytest.raises(KnowledgeSearchClientError) as caught:
        await tool.coroutine(query="question", runtime=runtime())
    assert caught.value.code == "embedding_unavailable"
    assert client.calls == 2


def test_deadline_is_new_per_invocation_and_private_state() -> None:
    middleware = KnowledgeDeadlineMiddleware()
    first = middleware.before_agent({}, None)
    second = middleware.before_agent({}, None)
    assert first is not None and second is not None
    assert time.time() + 179 <= first["knowledge_deadline"] <= time.time() + 181
    assert second["knowledge_deadline"] >= first["knowledge_deadline"]
    assert "knowledge_deadline" in middleware.state_schema.__annotations__


def test_official_call_limits_terminate_into_plain_terminal_instead_of_propagating() -> (
    None
):
    limits = create_knowledge_middleware()
    assert limits[1].run_limit == 4 and limits[1].exit_behavior == "end"
    assert limits[2].run_limit == 3 and limits[2].exit_behavior == "end"


@pytest.mark.asyncio
async def test_expired_deadline_yields_only_safe_terminal_messages() -> None:
    middleware = KnowledgeDeadlineMiddleware()

    async def should_not_run(request: object) -> None:
        raise AssertionError("expired deadline must not invoke the model or tool")

    request = SimpleNamespace(state={"knowledge_deadline": time.time() - 1})
    model_result = await middleware.awrap_model_call(request, should_not_run)
    assert isinstance(model_result, AIMessage)
    assert "检索暂不可用" in str(model_result.content)
    tool_request = SimpleNamespace(
        state={"knowledge_deadline": time.time() - 1},
        tool_call={"id": "call-1"},
    )
    tool_result = await middleware.awrap_tool_call(tool_request, should_not_run)
    assert isinstance(tool_result, ToolMessage)
    assert tool_result.status == "error"
    assert "检索暂不可用" in str(tool_result.content)


@pytest.mark.asyncio
async def test_exhausted_typed_retrieval_error_is_a_safe_tool_message(
    caplog: pytest.LogCaptureFixture,
) -> None:
    tool = create_search_knowledge_tool(
        client=FlakyClient(("qdrant_unavailable", "qdrant_unavailable")),
        context=KnowledgeResearchContext(),
    )
    message = await tool.ainvoke(
        {
            "name": "search_knowledge",
            "args": {"query": "question", "runtime": runtime()},
            "id": "call-1",
            "type": "tool_call",
        }
    )
    assert isinstance(message, ToolMessage)
    assert message.status == "error"
    assert message.artifact is None
    assert message.tool_call_id == "call-1"
    assert "qdrant_unavailable" not in str(message.content)
    assert "knowledge search call failed category=qdrant_unavailable" in caplog.text
    assert "call-1" not in caplog.text


@pytest.mark.asyncio
async def test_initial_unpinned_snapshot_instability_gets_one_retry() -> None:
    client = FlakyClient(("snapshot_unstable",))
    tool = create_search_knowledge_tool(
        client=client, context=KnowledgeResearchContext()
    )
    assert tool.coroutine is not None
    await tool.coroutine(query="question", runtime=runtime())
    assert client.calls == 2


@pytest.mark.asyncio
async def test_pinned_snapshot_instability_never_retries() -> None:
    client = FlakyClient(("snapshot_unstable",))
    tool = create_search_knowledge_tool(
        client=client, context=KnowledgeResearchContext()
    )
    assert tool.coroutine is not None
    prior = ToolMessage(
        content="safe",
        name="search_knowledge",
        tool_call_id="prior",
        artifact=KnowledgeSearchArtifact(snapshot_id="a" * 64).model_dump(mode="json"),
    )
    pinned = runtime()
    pinned.state["messages"] = [prior]
    with pytest.raises(KnowledgeSearchClientError) as caught:
        await tool.coroutine(query="question", runtime=pinned)
    assert caught.value.code == "snapshot_unstable"
    assert client.calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error",
    [
        RuntimeError("program defect"),
        ValueError("program defect"),
        asyncio.CancelledError(),
    ],
)
async def test_program_errors_and_cancellation_are_not_business_failures(error):
    middleware = KnowledgeDeadlineMiddleware()
    tool_request = SimpleNamespace(
        state={"knowledge_deadline": time.time() + 180}, tool_call={"id": "call-1"}
    )
    model_request = SimpleNamespace(
        state={"knowledge_deadline": time.time() + 180}, messages=[]
    )

    async def failing(_):
        raise error

    with pytest.raises(type(error)):
        await middleware.awrap_tool_call(tool_request, failing)
    with pytest.raises(type(error)):
        await middleware.awrap_model_call(model_request, failing)


def test_resume_preserves_private_absolute_deadline():
    cutoff = time.time() + 2
    assert KnowledgeDeadlineMiddleware().before_agent(
        {"knowledge_deadline": cutoff}, None
    ) == {"knowledge_deadline": cutoff}


@pytest.mark.asyncio
async def test_parallel_first_searches_cannot_mix_snapshots_in_a_model_request():
    request = SimpleNamespace(
        state={"knowledge_deadline": time.time() + 180},
        messages=[
            ToolMessage(
                content="safe",
                name="search_knowledge",
                tool_call_id=snapshot[0],
                artifact=KnowledgeSearchArtifact(snapshot_id=snapshot),
            )
            for snapshot in ("a" * 64, "b" * 64)
        ],
    )

    async def must_not_run(request):
        raise AssertionError("mixed snapshot must not reach model")

    result = await KnowledgeDeadlineMiddleware().awrap_model_call(request, must_not_run)
    assert "检索暂不可用" in result.text
