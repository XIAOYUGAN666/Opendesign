from uuid import UUID

import pytest
from pydantic import ValidationError

from app.agent.params.subagents.knowledge_researcher.scope import (
    AllActiveGlobalScope,
    KnowledgeResearchContext,
    SelectedScope,
)


def test_default_scope_is_global_even_for_a_workspace() -> None:
    context = KnowledgeResearchContext(workspace_id=UUID(int=7))
    assert context.scope == AllActiveGlobalScope()
    assert context.workspace_id == UUID(int=7)


def test_trusted_selected_scope_is_canonical_and_explicit_empty_is_preserved() -> None:
    first, second = UUID(int=1), UUID(int=2)
    context = KnowledgeResearchContext(
        scope=SelectedScope(knowledge_base_ids=(second, first, second))
    )
    assert context.scope.knowledge_base_ids == (first, second)
    assert SelectedScope(knowledge_base_ids=()).knowledge_base_ids == ()


def test_arbitrary_scope_or_ids_are_rejected() -> None:
    with pytest.raises(ValidationError):
        KnowledgeResearchContext(knowledge_base_ids=(UUID(int=1),))
    with pytest.raises(ValidationError):
        KnowledgeResearchContext(scope={"kind": "selected", "knowledgeBaseIds": ["bad"]})
