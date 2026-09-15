from uuid import UUID

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.agent.params.middleware.knowledge_citations.middleware import (
    KnowledgeCitationsMiddleware,
)
from app.agent.params.subagents.knowledge_researcher.schemas import (
    KnowledgeResearchResult,
    SafeEvidence,
)


def _evidence() -> SafeEvidence:
    return SafeEvidence(
        evidence_key="key1", knowledge_base_id=UUID(int=1), knowledge_base_name="KB",
        document_id=UUID(int=2), document_name="Doc", version_id=UUID(int=3),
        point_id=UUID(int=4), point_kind="text", page_index=0, excerpt="safe",
        retrieval_branches=("text_dense",),
    )


def _messages(final: str = "Grounded [E1]", task_content: str | None = None):
    result = KnowledgeResearchResult(
        status="success", answer="Child [E1]", cited_evidence_ids=("E1",),
        evidence=(_evidence(),), limitations=(), termination_reason="completed",
        snapshot_id="a" * 64,
        attempts={"logical_searches": 1, "physical_searches": 1, "model_calls": 2},
        elapsed_ms=100,
    )
    return [
        HumanMessage(content="question", id="user-1"),
        AIMessage(content="", id="parent-task", tool_calls=[{
            "id": "task-1", "name": "task", "args": {
                "description": "Research", "subagent_type": "knowledge-researcher"
            },
        }]),
        ToolMessage(content=task_content or result.model_dump_json(), tool_call_id="task-1"),
        AIMessage(content=final, id="final-1"),
    ]


def test_valid_parent_answer_emits_same_message_safe_citation(monkeypatch) -> None:
    emitted: list[tuple] = []
    monkeypatch.setattr(
        "app.agent.params.middleware.knowledge_citations.middleware.push_ui_message",
        lambda *args, **kwargs: emitted.append((args, kwargs)),
    )
    messages = _messages()
    update = KnowledgeCitationsMiddleware().after_agent({"messages": messages}, None)
    assert update is None
    assert len(emitted) == 1
    args, kwargs = emitted[0]
    assert args[0] == "knowledge_citations"
    assert args[1]["citations"][0]["evidenceId"] == "E1"
    assert kwargs["message"] is messages[-1]


def test_responses_api_text_blocks_validate_without_laundering_reasoning(monkeypatch) -> None:
    emitted: list[tuple] = []
    monkeypatch.setattr(
        "app.agent.params.middleware.knowledge_citations.middleware.push_ui_message",
        lambda *args, **kwargs: emitted.append((args, kwargs)),
    )
    messages = _messages()
    messages[-1] = AIMessage(
        id="final-1",
        content=[
            {"type": "reasoning", "summary": []},
            {"type": "text", "text": "Grounded [E1]"},
        ],
    )
    update = KnowledgeCitationsMiddleware().after_agent({"messages": messages}, None)
    assert update is None
    assert emitted[0][1]["message"] is messages[-1]


def test_parent_repeated_valid_citation_occurrence_emits_one_card(monkeypatch) -> None:
    emitted: list[tuple] = []
    monkeypatch.setattr(
        "app.agent.params.middleware.knowledge_citations.middleware.push_ui_message",
        lambda *args, **kwargs: emitted.append((args, kwargs)),
    )
    messages = _messages(final="Span [E1]. Same source confirms it [E1].")
    update = KnowledgeCitationsMiddleware().after_agent({"messages": messages}, None)
    assert update is None
    assert len(emitted[0][0][1]["citations"]) == 1


def test_unknown_final_citation_or_malformed_task_fails_closed(monkeypatch) -> None:
    emitted: list[object] = []
    monkeypatch.setattr(
        "app.agent.params.middleware.knowledge_citations.middleware.push_ui_message",
        lambda *args, **kwargs: emitted.append(args),
    )
    for messages in (_messages("Invented [E2]"), _messages(task_content="not json")):
        update = KnowledgeCitationsMiddleware().after_agent({"messages": messages}, None)
        assert update is not None
        assert update["messages"][0].id == "final-1"
        assert update["messages"][0].content == "无法验证知识库引用，暂不提供结论。"
    assert not emitted


def test_unrelated_tool_turn_is_untouched() -> None:
    messages = [HumanMessage(content="question", id="user-1"), AIMessage(content="done", id="final-1")]
    assert KnowledgeCitationsMiddleware().after_agent({"messages": messages}, None) is None


def test_duplicate_knowledge_task_calls_fail_closed() -> None:
    messages = _messages()
    parent = messages[1]
    assert isinstance(parent, AIMessage)
    parent.tool_calls.append({
        "id": "task-2", "name": "task", "args": {
            "description": "Research again", "subagent_type": "knowledge-researcher"
        },
    })
    update = KnowledgeCitationsMiddleware().after_agent({"messages": messages}, None)
    assert update is not None
    assert update["messages"][0].content == "无法验证知识库引用，暂不提供结论。"


def test_no_evidence_task_cannot_launder_unsupported_parent_prose(monkeypatch) -> None:
    emitted: list[object] = []
    monkeypatch.setattr(
        "app.agent.params.middleware.knowledge_citations.middleware.push_ui_message",
        lambda *args, **kwargs: emitted.append(args),
    )
    task = KnowledgeResearchResult(
        status="no_evidence", answer="知识库中未找到可引用的证据，无法给出可靠结论。",
        cited_evidence_ids=(), evidence=(), limitations=("没有可引用证据。",),
        termination_reason="no_evidence", snapshot_id="a" * 64,
        attempts={"logical_searches": 1, "physical_searches": 1, "model_calls": 2},
        elapsed_ms=100,
    )
    messages = _messages(final="Even without evidence, the span is 12 metres.", task_content=task.model_dump_json())
    update = KnowledgeCitationsMiddleware().after_agent({"messages": messages}, None)
    assert update is not None
    assert update["messages"][0].content == "知识库中未找到可引用的证据，无法给出可靠结论。"
    assert not emitted
