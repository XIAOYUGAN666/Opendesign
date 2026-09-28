"""Opt-in, read-only branch diagnosis on an already published disposable corpus."""

from __future__ import annotations

import asyncio
import os
import tempfile
from pathlib import Path
from uuid import UUID

import pytest
from dotenv import dotenv_values
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy.engine import make_url

from src.infrastructure.app_factory import (
    _close_owned_knowledge_integrations,
    _default_knowledge_integrations,
    uvicorn_selector_event_loop_factory,
)
from src.infrastructure.database.session import create_session_factory
from src.modules.knowledge.artifacts.store import ArtifactStore
from src.modules.knowledge.integrations.qdrant import KnowledgeVectorSearch
from src.modules.knowledge.retrieval.contracts import SelectedScope
from src.modules.knowledge.retrieval.evidence import project_candidates
from src.modules.knowledge.retrieval.profile import KnowledgeRetrievalProfileV1
from src.modules.knowledge.retrieval.query_embeddings import create_query_embeddings
from src.modules.knowledge.retrieval.snapshot import freeze_snapshot
from tests.integration.knowledge.test_knowledge_catalog_api import _settings

pytestmark = [pytest.mark.compatibility, pytest.mark.provider_live, pytest.mark.qdrant_live]

if os.getenv("RUN_KNOWLEDGE_EXISTING_DIAGNOSTIC") != "1":
    pytest.skip("explicit disposable-corpus diagnostic only", allow_module_level=True)


def test_published_handbook_page_anchor_by_qdrant_branch(record_property) -> None:
    """Compare non-answer query variants and bounded Qdrant branches without mutation."""
    workspace = Path(__file__).resolve().parents[3]
    values = dotenv_values(workspace / ".env")
    source = make_url(str(values["DATABASE_URL"]))
    name = os.environ["KNOWLEDGE_DIAGNOSTIC_DB_NAME"]
    assert name.startswith("api_server_test_") and name != source.database
    database_url = source.set(database=name).render_as_string(hide_password=False)
    data_dir = Path(os.environ["KNOWLEDGE_DIAGNOSTIC_DATA_DIR"]).resolve()
    temp_root = Path(tempfile.gettempdir()).resolve()
    assert data_dir.parent == temp_root and data_dir.name.startswith("opendesign-kb-native-")
    assert (
        data_dir / "knowledge" / "provider-cache" / "fastembed" / "models--Qdrant--bm25"
    ).is_dir()
    assert os.getenv("HF_HUB_OFFLINE") == "1"
    assert os.environ["KNOWLEDGE_DIAGNOSTIC_QDRANT_URL"] == "http://127.0.0.1:6333"
    base_id = UUID(os.environ["KNOWLEDGE_DIAGNOSTIC_BASE_ID"])
    document_id = UUID(os.environ["KNOWLEDGE_DIAGNOSTIC_DOCUMENT_ID"])
    expected_point = UUID(os.environ["KNOWLEDGE_DIAGNOSTIC_EXPECTED_POINT_ID"])
    for key in ("MINERU_TOKEN", "OPENAI_API_KEY", "OPENROUTER_API_KEY"):
        assert values.get(key)
    settings = _settings(database_url, data_dir).model_copy(
        update={
            "mineru_token": SecretStr(str(values["MINERU_TOKEN"])),
            "openai_api_key": SecretStr(str(values["OPENAI_API_KEY"])),
            "openrouter_api_key": SecretStr(str(values["OPENROUTER_API_KEY"])),
            "qdrant_url": AnyHttpUrl("http://127.0.0.1:6333"),
        }
    )
    artifact_store = ArtifactStore(data_dir / "knowledge", max_source_bytes=2_147_483_648)
    integrations = _default_knowledge_integrations(settings, artifact_store)
    session_factory = create_session_factory(settings)
    profile = KnowledgeRetrievalProfileV1()
    questions = {
        "original": "手册 3.2 节说受力构件计算应依据哪项规范？",
        "terms": "胶合木构件在各种受力情况下，计算应根据哪项规范？",
        "context": "胶合木设计手册 3.2 节 胶合木构件 受力 计算依据的技术规范",
    }

    async def diagnose() -> dict[str, tuple[bool, bool, int]]:
        try:
            snapshot = await freeze_snapshot(
                session_factory, SelectedScope(kind="selected", knowledge_base_ids=(base_id,))
            )
            assert base_id in snapshot.knowledge_base_ids
            assert any(item.document_id == document_id for item in snapshot.documents)
            await integrations.vector_store.verify_search_schema()
            results: dict[str, tuple[bool, bool, int]] = {}
            for question_label, question in questions.items():
                embeddings = await create_query_embeddings(
                    integrations.text_embeddings,
                    integrations.sparse_embeddings,
                    integrations.multimodal_embeddings,
                    question,
                    timeout_seconds=90,
                )
                for branch_label, names, branch_limit, final_limit in (
                    ("default", ("text_dense", "text_sparse", "multimodal_dense"), 30, 8),
                    ("text_dense", ("text_dense",), 30, 8),
                    ("default_wide", ("text_dense", "text_sparse", "multimodal_dense"), 100, 30),
                    ("text_dense_wide", ("text_dense",), 100, 30),
                ):
                    candidates = await integrations.vector_store.search(
                        KnowledgeVectorSearch(
                            knowledge_base_ids=snapshot.knowledge_base_ids,
                            version_ids=snapshot.version_ids,
                            embeddings=embeddings,
                            branch_limit=branch_limit,
                            final_limit=final_limit,
                            branch_names=names,
                        )
                    )
                    projected = project_candidates(snapshot, candidates, profile)
                    relevant = tuple(
                        item.safe for item in projected if item.safe.document_id == document_id
                    )
                    label = f"{question_label}_{branch_label}"
                    results[label] = (
                        any(
                            item.page_index == 23
                            or item.page_range is not None
                            and item.page_range[0] <= 23 <= item.page_range[1]
                            for item in relevant
                        ),
                        any(item.point_id == expected_point for item in relevant),
                        len(relevant),
                    )
            return results
        finally:
            await _close_owned_knowledge_integrations(integrations)
            await session_factory.kw["bind"].dispose()

    results = asyncio.run(diagnose(), loop_factory=uvicorn_selector_event_loop_factory)
    for label, (page_hit, point_hit, count) in results.items():
        record_property(f"{label}_pdf_page_24_hit", page_hit)
        record_property(f"{label}_exact_point_hit", point_hit)
        record_property(f"{label}_handbook_candidate_count", count)
    assert len(results) == 12
