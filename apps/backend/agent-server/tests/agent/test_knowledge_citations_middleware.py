from types import SimpleNamespace

import pytest
from langchain.agents.middleware import ModelResponse
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.types import Command
from app.agent.params.middleware.knowledge_citations.contract import VERIFIED_SOURCES_ARTIFACT_KEY
from app.agent.params.middleware.knowledge_citations.middleware import KnowledgeCitationsMiddleware
from app.agent.params.subagents.knowledge_researcher.middleware import validate_research_result
from tests.agent.test_knowledge_source_boundary import source, message, draft
from tests.agent.test_knowledge_publication import Model, PROBE


def request(name="knowledge-researcher", task_id="parent-task"):
    return SimpleNamespace(tool_call={"id": task_id, "name": "task", "args": {"subagent_type": name}})


async def task_return(middleware, *, name="knowledge-researcher", task_id="parent-task", result=None):
    result = result or validate_research_result(draft(), [message(source())])
    async def handler(_):
        return Command(update={"messages": [ToolMessage(content=result.model_dump_json(), tool_call_id=task_id)]})
    return await middleware.awrap_tool_call(request(name, task_id), handler)


@pytest.mark.asyncio
async def test_only_actual_registered_task_handler_return_gets_verified_artifact():
    middleware = KnowledgeCitationsMiddleware(knowledge_subagent_name="knowledge-researcher")
    actual = await task_return(middleware)
    result = actual.update["messages"][0]
    assert result.tool_call_id == "parent-task"
    assert result.artifact[VERIFIED_SOURCES_ARTIFACT_KEY][0]["task_tool_call_id"] == "parent-task"
    other = await task_return(middleware, name="another-child")
    assert other.update["messages"][0].artifact is None


@pytest.mark.asyncio
async def test_other_task_cannot_self_report_the_reserved_verified_source_artifact():
    middleware = KnowledgeCitationsMiddleware(knowledge_subagent_name="knowledge-researcher")
    async def handler(_):
        return Command(update={"messages": [ToolMessage(content="same shape",
            tool_call_id="parent-task", artifact={VERIFIED_SOURCES_ARTIFACT_KEY: [], "ordinary": "keep"})]})
    other = await middleware.awrap_tool_call(request("another-child"), handler)
    artifact = other.update["messages"][0].artifact
    assert VERIFIED_SOURCES_ARTIFACT_KEY not in artifact
    assert artifact["ordinary"] == "keep"


@pytest.mark.asyncio
async def test_known_failed_result_uses_official_error_status_without_changing_message_identity():
    middleware = KnowledgeCitationsMiddleware(knowledge_subagent_name="knowledge-researcher")
    failed = validate_research_result(draft(), [])
    result = (await task_return(middleware, result=failed)).update["messages"][0]
    assert result.status == "error" and result.tool_call_id == "parent-task"
    assert result.artifact[VERIFIED_SOURCES_ARTIFACT_KEY] == []


@pytest.mark.asyncio
async def test_child_interrupt_cancel_and_unhandled_error_are_not_swallowed():
    import asyncio
    from langgraph.errors import GraphInterrupt
    middleware = KnowledgeCitationsMiddleware(knowledge_subagent_name="knowledge-researcher")
    for error in (GraphInterrupt(()), asyncio.CancelledError(), RuntimeError("defect")):
        async def fail(_):
            raise error
        with pytest.raises(type(error)):
            await middleware.awrap_tool_call(request(), fail)


@pytest.mark.asyncio
async def test_root_references_support_multiple_tasks_and_keep_real_final_id(monkeypatch):
    emitted = []
    monkeypatch.setattr("app.agent.params.middleware.knowledge_citations.middleware.push_ui_message", lambda *a, **k: emitted.append((a,k)))
    middleware = KnowledgeCitationsMiddleware(knowledge_subagent_name="knowledge-researcher")
    tasks = [(await task_return(middleware, task_id=task_id)).update["messages"][0] for task_id in ("task-a", "task-b")]
    key = source().source_id
    state = {"messages": [HumanMessage(content="go"), *tasks]}
    model_request = SimpleNamespace(state=state, messages=state["messages"], model=Model(responses=[]), model_settings={},
        override=lambda **kwargs: SimpleNamespace(**kwargs))
    async def handler(_):
        return ModelResponse(result=[AIMessage(content=f"Grounded [{key}]", id="final-ai")])
    result = await middleware.awrap_model_call(model_request, handler)
    assert result.result[0].id == "final-ai"
    wire = emitted[0][0][1]
    assert wire["sourceMessageId"] == "final-ai"
    assert {item["taskToolCallId"] for item in wire["sources"]} == {"task-a", "task-b"}


@pytest.mark.asyncio
async def test_unverified_shape_does_not_grant_sources_and_rejected_text_is_replaced(monkeypatch):
    monkeypatch.setattr("app.agent.params.middleware.knowledge_citations.middleware.push_ui_message", lambda *a, **k: None)
    middleware = KnowledgeCitationsMiddleware(knowledge_subagent_name="knowledge-researcher")
    task = (await task_return(middleware)).update["messages"][0]
    state = {"messages": [HumanMessage(content="go"), task]}
    model_request = SimpleNamespace(state=state, messages=state["messages"], model=Model(responses=[]), model_settings={}, override=lambda **kwargs: SimpleNamespace(**kwargs))
    async def handler(_):
        return ModelResponse(result=[AIMessage(content=PROBE, id="same-ai")])
    result = await middleware.awrap_model_call(model_request, handler)
    assert result.result[0].id == "same-ai" and PROBE not in result.result[0].text
