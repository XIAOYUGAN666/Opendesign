from __future__ import annotations

import asyncio
from io import BytesIO
from pathlib import Path, PurePosixPath
from uuid import uuid4

from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from src.infrastructure.app_factory import create_app, uvicorn_selector_event_loop_factory
from src.infrastructure.database.session import create_session_factory
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore
from src.modules.knowledge.composition import KnowledgeIntegrations
from src.modules.knowledge.deletion import KnowledgeDeletionCoordinator
from tests.integration.knowledge.test_knowledge_catalog_api import _clear, _config, _settings

HEADERS = {"authorization": "Bearer public-token-for-integration-tests"}


class _VectorStore:
    def __init__(self) -> None:
        self.deleted = []

    async def delete_document(self, knowledge_base_id, document_id):
        self.deleted.append(("document", knowledge_base_id, document_id))

    async def delete_base(self, knowledge_base_id):
        self.deleted.append(("base", knowledge_base_id))


class _FailOnceVectorStore(_VectorStore):
    def __init__(self) -> None:
        super().__init__()
        self.fail = True

    async def delete_document(self, knowledge_base_id, document_id):
        if self.fail:
            self.fail = False
            raise RuntimeError("private qdrant failure")
        await super().delete_document(knowledge_base_id, document_id)


def test_document_deletion_journals_scope_and_finishes_all_stores(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    engine = create_engine(postgres_url)
    base_id, document_id, version_id, ingestion_id, terminal_id = (uuid4() for _ in range(5))
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO knowledge_bases (id,name,state) VALUES (:id,'Base','active')"),
            {"id": base_id},
        )
        connection.execute(
            text(
                "INSERT INTO knowledge_documents "
                "(id,knowledge_base_id,source_kind,source_identity_sha256,display_name,state) "
                "VALUES (:id,:base,'local_file',:sha,'beam.pdf','active')"
            ),
            {"id": document_id, "base": base_id, "sha": "a" * 64},
        )
        connection.execute(
            text(
                "INSERT INTO knowledge_document_versions "
                "(id,document_id,version_number,source_sha256,content_fingerprint_sha256,"
                "source_mime_type,source_size_bytes,mineru_model,mineru_output_version,"
                "artifact_manifest_sha256,publish_state,published_at) "
                "VALUES (:id,:document,1,:sha,:sha,'application/pdf',4,'vlm','api-v4',"
                ":sha,'published',CURRENT_TIMESTAMP)"
            ),
            {"id": version_id, "document": document_id, "sha": "b" * 64},
        )
        connection.execute(
            text("UPDATE knowledge_documents SET current_version_id=:version WHERE id=:id"),
            {"version": version_id, "id": document_id},
        )
        connection.execute(
            text(
                "INSERT INTO knowledge_ingestion_jobs "
                "(id,knowledge_base_id,document_id,version_id,source_kind,idempotency_key,"
                "display_name,stage,progress,attempt) "
                "VALUES (:id,:base,:document,:version,'local_file',:key,'beam.pdf',"
                "'source_prepared',20,1)"
            ),
            {
                "id": ingestion_id,
                "base": base_id,
                "document": document_id,
                "version": version_id,
                "key": uuid4(),
            },
        )
        connection.execute(
            text(
                "INSERT INTO knowledge_ingestion_jobs "
                "(id,knowledge_base_id,document_id,version_id,source_kind,idempotency_key,"
                "display_name,stage,progress,attempt,terminal_at) "
                "VALUES (:id,:base,:document,:version,'local_file',:key,'beam.pdf',"
                "'published',100,1,CURRENT_TIMESTAMP)"
            ),
            {
                "id": terminal_id,
                "base": base_id,
                "document": document_id,
                "version": version_id,
                "key": uuid4(),
            },
        )
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = ArtifactIds(base_id, document_id, version_id)
    store.write_immutable(ids, PurePosixPath("source/original.pdf"), BytesIO(b"safe"))
    ingestion_staging = store.root / "staging" / str(ingestion_id)
    ingestion_staging.mkdir(parents=True)
    (ingestion_staging / "private.cache").write_bytes(b"private")
    terminal_staging = store.root / "staging" / str(terminal_id)
    terminal_staging.mkdir(parents=True)
    (terminal_staging / "private.cache").write_bytes(b"private")
    vectors = _VectorStore()
    coordinator = KnowledgeDeletionCoordinator(
        create_session_factory(_settings(postgres_url, tmp_path)), store, vectors
    )

    async def delete_twice():
        return await asyncio.gather(
            coordinator.request_document_delete(base_id, document_id),
            coordinator.request_document_delete(base_id, document_id),
        )

    with asyncio.Runner(loop_factory=uvicorn_selector_event_loop_factory) as runner:
        result, duplicate = runner.run(delete_twice())

    with engine.connect() as connection:
        document = connection.execute(
            text("SELECT state,current_version_id FROM knowledge_documents WHERE id=:id"),
            {"id": document_id},
        ).one()
        journal = connection.execute(
            text(
                "SELECT state,writes_blocked,qdrant_deleted,artifacts_deleted,"
                "metadata_finalized,target_version_ids_json,artifact_roots_json "
                "FROM knowledge_deletion_jobs WHERE id=:id"
            ),
            {"id": result.id},
        ).one()
        ingestion = connection.execute(
            text(
                "SELECT stage,safe_error_category,terminal_at "
                "FROM knowledge_ingestion_jobs WHERE id=:id"
            ),
            {"id": ingestion_id},
        ).one()
    engine.dispose()
    assert result.state == "deleted"
    assert duplicate == result
    assert vectors.deleted == [("document", base_id, document_id)]
    assert not store.version_root(ids).exists()
    assert document.state == "deleted" and document.current_version_id is None
    assert journal[:5] == ("deleted", True, True, True, True)
    assert journal.target_version_ids_json == [str(version_id)]
    assert set(journal.artifact_roots_json) == {
        f"artifacts/{base_id}/{document_id}/{version_id}",
        f"staging/{ingestion_id}",
        f"staging/{terminal_id}",
    }
    assert not ingestion_staging.exists()
    assert not terminal_staging.exists()
    assert ingestion.stage == "terminal_failed"
    assert ingestion.safe_error_category == "delete_incomplete"
    assert ingestion.terminal_at is not None


def test_failed_document_deletion_resumes_same_journal_without_repeating_completed_steps(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    engine = create_engine(postgres_url)
    base_id, document_id, version_id = uuid4(), uuid4(), uuid4()
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO knowledge_bases (id,name,state) VALUES (:id,'Base','active')"),
            {"id": base_id},
        )
        connection.execute(
            text(
                "INSERT INTO knowledge_documents "
                "(id,knowledge_base_id,source_kind,source_identity_sha256,display_name,state) "
                "VALUES (:id,:base,'local_file',:sha,'beam.pdf','active')"
            ),
            {"id": document_id, "base": base_id, "sha": "a" * 64},
        )
        connection.execute(
            text(
                "INSERT INTO knowledge_document_versions "
                "(id,document_id,version_number,source_sha256,content_fingerprint_sha256,"
                "source_mime_type,source_size_bytes,mineru_model,mineru_output_version,"
                "artifact_manifest_sha256,publish_state,published_at) "
                "VALUES (:id,:document,1,:sha,:sha,'application/pdf',4,'vlm','api-v4',"
                ":sha,'published',CURRENT_TIMESTAMP)"
            ),
            {"id": version_id, "document": document_id, "sha": "b" * 64},
        )
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = ArtifactIds(base_id, document_id, version_id)
    store.write_immutable(ids, PurePosixPath("source/original.pdf"), BytesIO(b"safe"))
    vectors = _FailOnceVectorStore()
    coordinator = KnowledgeDeletionCoordinator(
        create_session_factory(_settings(postgres_url, tmp_path)), store, vectors
    )

    with asyncio.Runner(loop_factory=uvicorn_selector_event_loop_factory) as runner:
        failed = runner.run(coordinator.request_document_delete(base_id, document_id))
        restarted = KnowledgeDeletionCoordinator(
            create_session_factory(_settings(postgres_url, tmp_path)), store, vectors
        )
        assert runner.run(restarted.resume_pending()) == 1
        recovered = runner.run(restarted.request_document_delete(base_id, document_id))
        replay = runner.run(restarted.request_document_delete(base_id, document_id))

    with engine.connect() as connection:
        attempt = connection.execute(
            text("SELECT attempt FROM knowledge_deletion_jobs WHERE id=:id"),
            {"id": failed.id},
        ).scalar_one()
    engine.dispose()
    assert failed.state == "delete_failed"
    assert recovered.id == failed.id and recovered.state == "deleted"
    assert replay == recovered
    assert attempt == 2
    assert vectors.deleted == [("document", base_id, document_id)]
    assert not store.version_root(ids).exists()


def test_knowledge_base_deletion_snapshots_and_deletes_all_owned_versions(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    engine = create_engine(postgres_url)
    base_id, document_id, version_id = uuid4(), uuid4(), uuid4()
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO knowledge_bases (id,name,state) VALUES (:id,'Base','active')"),
            {"id": base_id},
        )
        connection.execute(
            text(
                "INSERT INTO knowledge_documents "
                "(id,knowledge_base_id,source_kind,source_identity_sha256,display_name,state) "
                "VALUES (:id,:base,'local_file',:sha,'beam.pdf','active')"
            ),
            {"id": document_id, "base": base_id, "sha": "a" * 64},
        )
        connection.execute(
            text(
                "INSERT INTO knowledge_document_versions "
                "(id,document_id,version_number,source_sha256,content_fingerprint_sha256,"
                "source_mime_type,source_size_bytes,mineru_model,mineru_output_version,"
                "artifact_manifest_sha256,publish_state,published_at) "
                "VALUES (:id,:document,1,:sha,:sha,'application/pdf',4,'vlm','api-v4',"
                ":sha,'published',CURRENT_TIMESTAMP)"
            ),
            {"id": version_id, "document": document_id, "sha": "b" * 64},
        )
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = ArtifactIds(base_id, document_id, version_id)
    store.write_immutable(ids, PurePosixPath("source/original.pdf"), BytesIO(b"safe"))
    vectors = _VectorStore()
    coordinator = KnowledgeDeletionCoordinator(
        create_session_factory(_settings(postgres_url, tmp_path)), store, vectors
    )

    with asyncio.Runner(loop_factory=uvicorn_selector_event_loop_factory) as runner:
        result = runner.run(coordinator.request_knowledge_base_delete(base_id))

    with engine.connect() as connection:
        base_state = connection.execute(
            text("SELECT state FROM knowledge_bases WHERE id=:id"), {"id": base_id}
        ).scalar_one()
        document_state = connection.execute(
            text("SELECT state FROM knowledge_documents WHERE id=:id"), {"id": document_id}
        ).scalar_one()
    engine.dispose()
    assert result.state == "deleted"
    assert base_state == document_state == "deleted"
    assert vectors.deleted == [("base", base_id)]
    assert not store.version_root(ids).exists()


def test_public_delete_route_replays_safe_deleted_journal(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    engine = create_engine(postgres_url)
    base_id = uuid4()
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO knowledge_bases (id,name,state) VALUES (:id,'Base','active')"),
            {"id": base_id},
        )
    engine.dispose()
    vectors = _VectorStore()
    app = create_app(
        _settings(postgres_url, tmp_path),
        knowledge_integrations=KnowledgeIntegrations(
            object(), object(), object(), object(), vectors
        ),
    )

    with TestClient(app) as client:
        assert client.delete(f"/api/v1/knowledge-bases/{base_id}").status_code == 401
        first = client.delete(f"/api/v1/knowledge-bases/{base_id}", headers=HEADERS)
        replay = client.delete(f"/api/v1/knowledge-bases/{base_id}", headers=HEADERS)

    assert first.status_code == 200
    assert replay.json() == first.json()
    assert set(first.json()) == {
        "id",
        "knowledgeBaseId",
        "documentId",
        "state",
        "errorCategory",
        "createdAt",
        "updatedAt",
    }
