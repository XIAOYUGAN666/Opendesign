from uuid import UUID

import pytest
from langchain_core.messages import ToolMessage

from app.agent.params.subagents.knowledge_researcher.registry import (
    EvidenceRegistryError,
    KnowledgeToolArtifact,
    build_registry,
)
from app.agent.params.subagents.knowledge_researcher.schemas import SafeEvidence


def _evidence(key: str) -> SafeEvidence:
    return SafeEvidence(
        evidence_key=key,
        knowledge_base_id=UUID(int=1),
        knowledge_base_name="KB",
        document_id=UUID(int=2),
        document_name="Doc",
        version_id=UUID(int=3),
        point_id=UUID(int=4),
        point_kind="text",
        page_index=0,
        excerpt="excerpt",
        retrieval_branches=("text_dense",),
    )


def test_registry_assigns_stable_ids_from_actual_tool_artifacts() -> None:
    first = KnowledgeToolArtifact(snapshot_id="a" * 64, evidence=(_evidence("key1"),))
    second = KnowledgeToolArtifact(snapshot_id="a" * 64, evidence=(_evidence("key1"), _evidence("key2")))
    messages = [
        ToolMessage(content="safe", name="search_knowledge", tool_call_id="one", artifact=first.model_dump(mode="json")),
        ToolMessage(content="safe", name="search_knowledge", tool_call_id="two", artifact=second.model_dump(mode="json")),
    ]
    registry = build_registry(messages)
    assert registry.snapshot_id == "a" * 64
    assert tuple(registry.evidence) == ("E1", "E2")
    assert registry.evidence["E1"].evidence_key == "key1"
    assert registry.evidence["E2"].evidence_key == "key2"


def test_registry_rejects_second_snapshot() -> None:
    messages = [
        ToolMessage(content="a", name="search_knowledge", tool_call_id="one", artifact=KnowledgeToolArtifact(snapshot_id="a" * 64, evidence=()).model_dump(mode="json")),
        ToolMessage(content="b", name="search_knowledge", tool_call_id="two", artifact=KnowledgeToolArtifact(snapshot_id="b" * 64, evidence=()).model_dump(mode="json")),
    ]
    with pytest.raises(ValueError, match="snapshot"):
        build_registry(messages)


def test_registry_accepts_query_dependent_branches_for_the_same_source_point() -> None:
    first = _evidence("key1")
    second = first.model_copy(update={"retrieval_branches": ("text_sparse",)})
    messages = [
        ToolMessage(content="safe", name="search_knowledge", tool_call_id="one", artifact=KnowledgeToolArtifact(snapshot_id="a" * 64, evidence=(first,)).model_dump(mode="json")),
        ToolMessage(content="safe", name="search_knowledge", tool_call_id="two", artifact=KnowledgeToolArtifact(snapshot_id="a" * 64, evidence=(second,)).model_dump(mode="json")),
    ]
    registry = build_registry(messages)
    assert tuple(registry.evidence) == ("E1",)
    assert registry.evidence["E1"] == first


def test_registry_still_rejects_changed_source_page_for_the_same_key() -> None:
    first = _evidence("key1")
    altered = first.model_copy(update={"page_index": 1})
    messages = [
        ToolMessage(content="safe", name="search_knowledge", tool_call_id="one", artifact=KnowledgeToolArtifact(snapshot_id="a" * 64, evidence=(first,)).model_dump(mode="json")),
        ToolMessage(content="safe", name="search_knowledge", tool_call_id="two", artifact=KnowledgeToolArtifact(snapshot_id="a" * 64, evidence=(altered,)).model_dump(mode="json")),
    ]
    with pytest.raises(EvidenceRegistryError) as failure:
        build_registry(messages)
    assert failure.value.category == "conflicting_evidence"
