from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from src.infrastructure.database.session import create_session_factory
from src.interfaces.api.dependencies import get_knowledge_service
from src.modules.common.exceptions import ApiContractViolation
from src.modules.knowledge.composition import KnowledgeIntegrations
from src.modules.knowledge.service import KnowledgeService
from tests.unit.infrastructure.test_settings import make_settings


def test_dependency_constructs_service_from_exact_app_owned_state(tmp_path) -> None:
    integrations = KnowledgeIntegrations(
        mineru=object(),
        text_embeddings=object(),
        sparse_embeddings=object(),
        multimodal_embeddings=object(),
        vector_store=object(),
    )
    session_factory = create_session_factory(make_settings())
    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(
                session_factory=session_factory,
                knowledge_artifact_root=tmp_path / "knowledge",
                knowledge_integrations=integrations,
                knowledge_max_source_bytes=2_147_483_648,
            )
        )
    )
    service = get_knowledge_service(request)
    assert isinstance(service, KnowledgeService)
    assert service.session_factory is session_factory
    assert service.artifact_root == tmp_path / "knowledge"
    assert service.integrations is integrations
    assert service.max_source_bytes == 2_147_483_648


@pytest.mark.parametrize(
    "missing", ["session_factory", "knowledge_artifact_root", "knowledge_max_source_bytes"]
)
def test_dependency_fails_closed_when_composition_is_missing(tmp_path, missing) -> None:
    state = {
        "session_factory": create_session_factory(make_settings()),
        "knowledge_artifact_root": Path(tmp_path),
        "knowledge_integrations": KnowledgeIntegrations(
            object(), object(), object(), object(), object()
        ),
        "knowledge_max_source_bytes": 2_147_483_648,
    }
    state.pop(missing)
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(**state)))
    with pytest.raises(ApiContractViolation):
        get_knowledge_service(request)
