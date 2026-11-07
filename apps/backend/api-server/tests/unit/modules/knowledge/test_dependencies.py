from __future__ import annotations

from types import SimpleNamespace

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from src.interfaces.api.dependencies import get_knowledge_service
from src.modules.common.exceptions import ApiContractViolation
from src.modules.knowledge.artifacts.store import ArtifactStore
from src.modules.knowledge.service import KnowledgeService


def test_dependency_returns_the_exact_single_lifespan_owned_service(tmp_path):
    sessions = async_sessionmaker()
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1000)
    owned = KnowledgeService(sessions, store)
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(knowledge_service=owned)))
    first = get_knowledge_service(request)
    assert first is get_knowledge_service(request) is owned
    assert first.store is store
    assert first.session_factory is sessions


@pytest.mark.parametrize(
    "state",
    [
        SimpleNamespace(),
        SimpleNamespace(knowledge_service=None),
        SimpleNamespace(knowledge_service=object()),
    ],
)
def test_dependency_fails_closed_without_the_composed_service(state):
    request = SimpleNamespace(app=SimpleNamespace(state=state))
    with pytest.raises(ApiContractViolation):
        get_knowledge_service(request)
