"""Opt-in real PDF -> publication -> scoped retrieval in disposable stores only."""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
import os
import sys
import time
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import pytest
from alembic import command
from pydantic import AnyHttpUrl, SecretStr
from sqlalchemy import create_engine, text

from src.infrastructure.app_factory import (
    _close_owned_knowledge_integrations,
    _default_knowledge_integrations,
    uvicorn_selector_event_loop_factory,
)
from src.infrastructure.database.session import create_session_factory
from src.modules.knowledge.artifacts.store import ArtifactStore
from src.modules.knowledge.exceptions import KnowledgeSearchFailure
from src.modules.knowledge.ingestion.pipeline import compose_knowledge_worker
from src.modules.knowledge.retrieval.contracts import KnowledgeSearchRequest
from src.modules.knowledge.retrieval.coordinator import KnowledgeRetrievalCoordinator
from src.modules.knowledge.schemas import LocalFileIngestionRequest, LocalFileSelection
from src.modules.knowledge.service import KnowledgeService
from tests.compatibility.knowledge.conftest import safe_probe
from tests.integration.knowledge.test_knowledge_catalog_api import _clear, _config, _settings

pytestmark = [pytest.mark.compatibility, pytest.mark.provider_live, pytest.mark.qdrant_live]

if os.getenv("RUN_KNOWLEDGE_CORPUS_LIVE") != "1":
    pytest.skip("set RUN_KNOWLEDGE_CORPUS_LIVE=1", allow_module_level=True)


class _SafePhaseLabel:
    def __init__(self, state: dict[str, str]) -> None:
        self.state = state

    def __str__(self) -> str:
        return f"representative knowledge corpus phase={self.state['phase']}"


def test_real_pdf_publishes_then_searches_only_its_base(
    postgres_url: str, tmp_path: Path, record_property
) -> None:
    phase = {"phase": "source_preflight"}
    with safe_probe(_SafePhaseLabel(phase)):
        source = Path(os.environ["KNOWLEDGE_EVAL_PDF"])
        gold_path = (
            Path(__file__).resolve().parents[2]
            / "evaluation"
            / "knowledge_retrieval"
            / "gb55001-2021-gold-v1.json"
        )
        gold = json.loads(gold_path.read_text(encoding="utf-8"))
        sources = [(source, gold)]
        second_source_path = os.environ.get("KNOWLEDGE_EVAL_GLULAM_PDF")
        if second_source_path:
            second_gold = json.loads(
                (gold_path.parent / "glulam-handbook-2025-gold-v1.json").read_text(encoding="utf-8")
            )
            sources.append((Path(second_source_path), second_gold))
        for source_path, source_gold in sources:
            assert source_path.is_file()
            digest = hashlib.sha256()
            with source_path.open("rb") as reader:
                for chunk in iter(lambda: reader.read(1024 * 1024), b""):
                    digest.update(chunk)
            assert digest.hexdigest() == source_gold["document"]["sha256"]
        qdrant_url = os.environ.get("QDRANT_URL", "")
        assert qdrant_url == "http://127.0.0.1:6334"
        assert all(
            os.environ.get(name)
            for name in ("MINERU_TOKEN", "OPENAI_API_KEY", "OPENROUTER_API_KEY")
        )
        proxy_url = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""
        parsed_proxy = urlsplit(proxy_url)
        assert parsed_proxy.scheme == "http"
        assert parsed_proxy.hostname in {"127.0.0.1", "localhost", "::1"}
        assert parsed_proxy.port is not None
        assert not (parsed_proxy.username or parsed_proxy.password or parsed_proxy.query)
        cdn_address = os.environ.get("KNOWLEDGE_EVAL_MINERU_CDN_ADDRESS", "")
        assert ip_address(cdn_address).is_global

        phase["phase"] = "database_setup"
        command.upgrade(_config(postgres_url), "head")
        _clear(postgres_url)
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        settings = _settings(postgres_url, data_dir).model_copy(
            update={
                "mineru_token": SecretStr(os.environ["MINERU_TOKEN"]),
                "openai_api_key": SecretStr(os.environ["OPENAI_API_KEY"]),
                "openrouter_api_key": SecretStr(os.environ["OPENROUTER_API_KEY"]),
                "qdrant_url": AnyHttpUrl(qdrant_url),
                "knowledge_mineru_proxy_url": SecretStr(proxy_url),
                "knowledge_mineru_cdn_addresses": (cdn_address,),
            }
        )
        session_factory = create_session_factory(settings)
        artifact_store = ArtifactStore(data_dir / "knowledge", max_source_bytes=2_147_483_648)
        integrations = _default_knowledge_integrations(settings, artifact_store)
        engine = create_engine(postgres_url)
        base_ids = [uuid4() for _ in sources]
        owned_closed = False
        try:
            phase["phase"] = "base_insert"
            with engine.begin() as connection:
                for base_id in base_ids:
                    connection.execute(
                        text(
                            "INSERT INTO knowledge_bases (id,name,state) "
                            "VALUES (:id,'representative corpus evaluation','active')"
                        ),
                        {"id": base_id},
                    )
            service = KnowledgeService(
                session_factory, data_dir / "knowledge", None, max_source_bytes=2_147_483_648
            )
            worker = compose_knowledge_worker(
                session_factory, artifact_store, integrations, concurrency=1
            )
            with asyncio.Runner(loop_factory=uvicorn_selector_event_loop_factory) as runner:
                phase["phase"] = "local_acceptance"
                versions = []
                for document_ordinal, ((source_path, _), base_id) in enumerate(
                    zip(sources, base_ids, strict=True)
                ):
                    phase["phase"] = f"local_acceptance_document={document_ordinal + 1}"
                    accepted = runner.run(
                        service.accept_local_files(
                            base_id,
                            LocalFileIngestionRequest(
                                idempotency_key=uuid4(),
                                files=(
                                    LocalFileSelection(ordinal=0, selected_path=str(source_path)),
                                ),
                            ),
                        )
                    )[0]
                    phase["phase"] = f"provider_pipeline_document={document_ordinal + 1}"
                    runner.run(worker.pipeline.run(UUID(str(accepted.id))))
                    phase["phase"] = f"publication_check_document={document_ordinal + 1}"
                    with engine.connect() as connection:
                        row = connection.execute(
                            text(
                                "SELECT j.stage,j.safe_error_category,"
                                "d.current_version_id,v.id AS version_id "
                                "FROM knowledge_ingestion_jobs j "
                                "JOIN knowledge_documents d ON d.id=j.document_id "
                                "JOIN knowledge_document_versions v ON v.id=j.version_id "
                                "WHERE j.id=:job_id"
                            ),
                            {"job_id": accepted.id},
                        ).one()
                    phase["phase"] = (
                        f"publication_check_document={document_ordinal + 1}:"
                        f"{row.stage}:{row.safe_error_category or 'none'}"
                    )
                    assert row.stage == "published"
                    assert row.current_version_id == row.version_id
                    versions.append(row.version_id)
                coordinator = KnowledgeRetrievalCoordinator(
                    session_factory,
                    integrations.text_embeddings,
                    integrations.sparse_embeddings,
                    integrations.multimodal_embeddings,
                    integrations.vector_store,
                    artifact_store,
                )
                anchor_count = 0
                anchor_hit_count = 0
                successful_queries = 0
                unavailable_queries = 0
                latencies_ms = []
                for document_ordinal, ((_, document_gold), base_id, version_id) in enumerate(
                    zip(sources, base_ids, versions, strict=True)
                ):
                    for ordinal, example in enumerate(document_gold["examples"]):
                        phase["phase"] = (
                            f"scoped_retrieval_document={document_ordinal + 1}_case={ordinal + 1}"
                        )
                        source_anchor = example["outputs"]["source"]
                        if source_anchor is not None:
                            anchor_count += 1
                        started = time.perf_counter()
                        try:
                            result = runner.run(
                                coordinator.search(
                                    KnowledgeSearchRequest.model_validate(
                                        {
                                            "query": example["inputs"]["question"],
                                            "scope": {
                                                "kind": "selected",
                                                "knowledgeBaseIds": [str(base_id)],
                                            },
                                        }
                                    )
                                )
                            )
                        except Exception as error:  # Safe code only.
                            safe_code = (
                                error.details.get("code", "none")
                                if isinstance(error, KnowledgeSearchFailure)
                                else "none"
                            )
                            phase["phase"] = (
                                f"scoped_retrieval_document={document_ordinal + 1}_case={ordinal + 1}:"
                                f"{type(error).__name__}:{safe_code}"
                            )
                            if isinstance(error, KnowledgeSearchFailure) and safe_code in {
                                "embedding_unavailable",
                                "qdrant_unavailable",
                                "request_timeout",
                            }:
                                unavailable_queries += 1
                                latencies_ms.append((time.perf_counter() - started) * 1000)
                                continue
                            raise
                        latencies_ms.append((time.perf_counter() - started) * 1000)
                        successful_queries += 1
                        phase["phase"] = (
                            f"retrieval_result_document={document_ordinal + 1}_case={ordinal + 1}:"
                            f"status={result.status}:evidence={len(result.evidence)}"
                        )
                        assert result.resolved_knowledge_base_ids == (base_id,)
                        assert len({item.evidence_key for item in result.evidence}) == len(
                            result.evidence
                        )
                        assert all(item.knowledge_base_id == base_id for item in result.evidence)
                        assert all(item.version_id == version_id for item in result.evidence)
                        if source_anchor is not None:
                            anchor_hit_count += int(
                                any(
                                    item.page_index == source_anchor["pdf_page"] - 1
                                    for item in result.evidence
                                )
                            )
                if len(sources) == 2:
                    phase["phase"] = "dual_document_selected_scope"
                    dual_result = runner.run(
                        coordinator.search(
                            KnowledgeSearchRequest.model_validate(
                                {
                                    "query": (
                                        "普通房屋的设计工作年限是多少，胶合木梁与砖石支座"
                                        "连接需要留多少空隙？请分别指出出处。"
                                    ),
                                    "scope": {
                                        "kind": "selected",
                                        "knowledgeBaseIds": [str(base_id) for base_id in base_ids],
                                    },
                                }
                            )
                        )
                    )
                    expected_versions = dict(zip(base_ids, versions, strict=True))
                    assert set(dual_result.resolved_knowledge_base_ids) == set(base_ids)
                    assert all(
                        item.knowledge_base_id in expected_versions
                        and item.version_id == expected_versions[item.knowledge_base_id]
                        for item in dual_result.evidence
                    )
                    assert len({item.evidence_key for item in dual_result.evidence}) == len(
                        dual_result.evidence
                    )
                    record_property(
                        "dual_document_evidence_base_count",
                        len({item.knowledge_base_id for item in dual_result.evidence}),
                    )
                record_property("corpus_document_count", len(sources))
                record_property(
                    "corpus_case_count", sum(len(item[1]["examples"]) for item in sources)
                )
                record_property("source_anchor_count", anchor_count)
                record_property("anchor_page_hit_count", anchor_hit_count)
                record_property("anchor_page_hit_rate", round(anchor_hit_count / anchor_count, 4))
                record_property("successful_query_count", successful_queries)
                record_property("unavailable_query_count", unavailable_queries)
                record_property(
                    "p95_query_latency_ms",
                    round(sorted(latencies_ms)[math.ceil(0.95 * len(latencies_ms)) - 1], 2),
                )
                assert successful_queries > 0
                phase["phase"] = "owned_cleanup_same_loop"
                runner.run(_close_owned_knowledge_integrations(integrations))
                owned_closed = True
                phase["phase"] = "complete"
        finally:
            pending_error = sys.exc_info()[0]
            engine.dispose()
            if not owned_closed:
                try:
                    with asyncio.Runner(loop_factory=uvicorn_selector_event_loop_factory) as runner:
                        runner.run(_close_owned_knowledge_integrations(integrations))
                except Exception as cleanup_error:  # Preserve original failure.
                    if pending_error is None:
                        phase["phase"] = f"owned_cleanup:{type(cleanup_error).__name__}"
                        raise
