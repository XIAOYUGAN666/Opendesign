from __future__ import annotations

import asyncio
import json
import zipfile
from pathlib import Path, PurePosixPath
from uuid import UUID, uuid4

from alembic import command
from pypdf import PdfWriter
from sqlalchemy import create_engine, text

from src.infrastructure.app_factory import uvicorn_selector_event_loop_factory
from src.infrastructure.database.session import create_session_factory
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactReference, ArtifactStore
from src.modules.knowledge.composition import (
    DenseEmbedding,
    KnowledgeIntegrations,
    SparseEmbedding,
)
from src.modules.knowledge.deletion import KnowledgeDeletionCoordinator
from src.modules.knowledge.ingestion.pipeline import compose_knowledge_worker
from src.modules.knowledge.integrations.mineru import (
    MinerUArtifactSet,
    MinerUState,
    MinerUStatus,
    MinerUSubmission,
)
from src.modules.knowledge.integrations.qdrant import PointVerification
from src.modules.knowledge.schemas import LocalFileIngestionRequest, LocalFileSelection
from src.modules.knowledge.service import KnowledgeService
from tests.integration.knowledge.test_knowledge_catalog_api import _clear, _config, _settings


class _SyntheticMinerU:
    def __init__(self) -> None:
        self.submissions = 0

    async def submit_file(self, segment):
        self.submissions += 1
        return MinerUSubmission("batch", segment.data_id, batch_id="synthetic-batch")

    async def submit_webpage(self, source):
        raise AssertionError("webpage submission is outside this test")

    async def poll(self, submission):
        return MinerUStatus(MinerUState.SUCCEEDED, 100)

    async def save_all(self, submission, destination):
        destination.mkdir(parents=True)
        archive = destination / "synthetic-result.zip"
        blocks = [
            {
                "type": "text",
                "page_idx": 0,
                "text": "Verified engineering text.",
                "source_path": r"C:\private\source.pdf",
                "request_body": "x" * 70_000,
            },
            {
                "type": "image",
                "page_idx": 0,
                "img_path": "assets/diagram.png",
                "caption": "Connection diagram",
            },
            {
                "type": "table",
                "page_idx": 0,
                "table_body": "| A | B |\n| - | - |\n| 1 | 2 |",
                "img_path": "assets/table.png",
            },
            {
                "type": "equation",
                "page_idx": 0,
                "latex": "E = mc^2",
                "img_path": "assets/formula.png",
            },
        ]
        with zipfile.ZipFile(archive, "w") as target:
            target.writestr("document.md", "# Synthetic engineering document")
            target.writestr("document_content_list.json", json.dumps(blocks))
            for name in ("diagram.png", "table.png", "formula.png"):
                target.writestr(f"assets/{name}", b"synthetic-png-bytes-" + name.encode())
            target.writestr("provider-extra.bin", b"retained-provider-output")
        return MinerUArtifactSet(archive)


class _TextEmbeddings:
    async def embed_documents(self, inputs):
        return tuple(
            DenseEmbedding(
                attribution_id=item.attribution_id,
                model="text-embedding-3-small",
                dimensions=1536,
                input_sha256=item.input_sha256,
                values=(1.0,) + (0.0,) * 1535,
            )
            for item in inputs
        )


class _SparseEmbeddings:
    async def embed_documents(self, inputs):
        return tuple(
            SparseEmbedding(
                model="Qdrant/bm25",
                tokenizer_version="synthetic-v1",
                input_sha256="0" * 64,
                indices=(1, 7),
                values=(1.0, 0.5),
            )
            for _ in inputs
        )


class _MultimodalEmbeddings:
    async def embed_assets(self, inputs):
        return tuple(
            DenseEmbedding(
                attribution_id=item.attribution_id,
                model="google/gemini-embedding-2",
                dimensions=768,
                input_sha256=item.input_sha256,
                values=(1.0,) + (0.0,) * 767,
            )
            for item in inputs
        )


class _TaskVectorStore:
    def __init__(self) -> None:
        self.points = ()
        self.deleted_documents: list[tuple[UUID, UUID]] = []

    async def ensure_schema(self):
        return None

    async def upsert_points(self, knowledge_base_id, points):
        assert all(point.payload.knowledge_base_id == knowledge_base_id for point in points)
        self.points = points

    async def verify_points(self, knowledge_base_id, point_ids):
        selected = tuple(
            point
            for point in self.points
            if point.payload.knowledge_base_id == knowledge_base_id and point.point_id in point_ids
        )
        return PointVerification(
            verified_ids=tuple(point.point_id for point in selected),
            vector_names={point.point_id: frozenset(point.vectors) for point in selected},
            version_ids={point.point_id: point.payload.version_id for point in selected},
        )

    async def delete_document(self, knowledge_base_id, document_id):
        self.deleted_documents.append((knowledge_base_id, document_id))
        self.points = tuple(
            point
            for point in self.points
            if not (
                point.payload.knowledge_base_id == knowledge_base_id
                and point.payload.document_id == document_id
            )
        )

    async def delete_base(self, knowledge_base_id):
        self.points = tuple(
            point for point in self.points if point.payload.knowledge_base_id != knowledge_base_id
        )


def _pdf(path: Path) -> Path:
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    with path.open("wb") as target:
        writer.write(target)
    return path


def test_full_pipeline_preserves_evidence_publishes_idempotently_and_deletes(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    settings = _settings(postgres_url, data_dir)
    source = _pdf(tmp_path / "synthetic.pdf")
    engine = create_engine(postgres_url)
    base_id = uuid4()
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO knowledge_bases (id,name,state) VALUES (:id,'E2E','active')"),
            {"id": base_id},
        )

    store = ArtifactStore(data_dir / "knowledge", max_source_bytes=2_147_483_648)
    vectors = _TaskVectorStore()
    mineru = _SyntheticMinerU()
    integrations = KnowledgeIntegrations(
        mineru,
        _TextEmbeddings(),
        _SparseEmbeddings(),
        _MultimodalEmbeddings(),
        vectors,
    )
    session_factory = create_session_factory(settings)
    service = KnowledgeService(
        session_factory,
        data_dir / "knowledge",
        integrations,
        max_source_bytes=2_147_483_648,
    )

    with asyncio.Runner(loop_factory=uvicorn_selector_event_loop_factory) as runner:
        accepted = runner.run(
            service.accept_local_files(
                base_id,
                LocalFileIngestionRequest(
                    idempotency_key=uuid4(),
                    files=(LocalFileSelection(ordinal=0, selected_path=str(source)),),
                ),
            )
        )[0]
        worker = compose_knowledge_worker(session_factory, store, integrations, concurrency=1)
        runner.run(worker.pipeline.run(UUID(str(accepted.id))))
        # A fresh worker replay must observe the published terminal state without provider replay.
        restarted = compose_knowledge_worker(session_factory, store, integrations, concurrency=1)
        runner.run(restarted.pipeline.run(UUID(str(accepted.id))))

    with engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT j.stage,j.checkpoint_json,d.id AS document_id,d.current_version_id,"
                "v.id AS version_id,v.publish_state,v.block_count,v.chunk_count,v.point_count "
                "FROM knowledge_ingestion_jobs j "
                "JOIN knowledge_documents d ON d.id=j.document_id "
                "JOIN knowledge_document_versions v ON v.id=j.version_id WHERE j.id=:id"
            ),
            {"id": accepted.id},
        ).one()

    assert row.stage == "published" and row.publish_state == "published"
    assert row.current_version_id == row.version_id
    assert row.block_count >= 4 and row.chunk_count > 0 and row.point_count == len(vectors.points)
    assert mineru.submissions == 1
    assert {point.payload.point_kind.value for point in vectors.points} >= {
        "text_chunk",
        "image",
        "table",
        "formula",
    }
    assert all(point.payload.page_index == 0 for point in vectors.points)
    assert all(point.payload.knowledge_base_id == base_id for point in vectors.points)
    assert any(
        set(point.vectors) == {"text_dense", "text_sparse", "multimodal_dense"}
        for point in vectors.points
    )
    serialized_payloads = "\n".join(point.payload.model_dump_json() for point in vectors.points)
    assert r"C:\private\source.pdf" not in serialized_payloads
    assert "x" * 1_000 not in serialized_payloads
    assert any(point.payload.raw_redactions for point in vectors.points)

    version_root = (
        store.root / "artifacts" / str(base_id) / str(row.document_id) / str(row.version_id)
    )
    source_manifest = json.loads((version_root / "manifests" / "artifacts.json").read_bytes())
    source_records = source_manifest["artifacts"]
    assert any(record["relativePath"].startswith("source/original.") for record in source_records)
    coverage_checkpoint = row.checkpoint_json["pipelineStages"]["coverage_verified"]
    pipeline_records = coverage_checkpoint["artifacts"]
    relative_files = {record["relative_path"] for record in pipeline_records}
    assert any(path.endswith("raw-result.zip") for path in relative_files)
    for suffix in (
        "document.md",
        "document_content_list.json",
        "assets/diagram.png",
        "assets/table.png",
        "assets/formula.png",
        "provider-extra.bin",
    ):
        assert any(path.endswith(suffix) for path in relative_files)
    assert {
        "manifests/mineru.json",
        "manifests/normalization.json",
        "manifests/chunking.json",
        "manifests/embedding.json",
        "manifests/indexing.json",
    } <= relative_files
    artifact_ids = ArtifactIds(base_id, row.document_id, row.version_id)
    for record in (*source_records, *pipeline_records):
        reference = ArtifactReference(
            artifact_ids,
            PurePosixPath(record.get("relativePath", record.get("relative_path"))),
            record.get("sizeBytes", record.get("size_bytes")),
            record["sha256"],
        )
        with store.open_verified(reference) as artifact:
            assert artifact.read(1)
    assert coverage_checkpoint["counts"] == {
        "blockCount": row.block_count,
        "chunkCount": row.chunk_count,
        "pointCount": row.point_count,
    }

    coordinator = KnowledgeDeletionCoordinator(session_factory, store, vectors)
    with asyncio.Runner(loop_factory=uvicorn_selector_event_loop_factory) as runner:
        deleted = runner.run(coordinator.request_document_delete(base_id, row.document_id))
        replay = runner.run(coordinator.request_document_delete(base_id, row.document_id))
        runner.run(session_factory.kw["bind"].dispose())
    engine.dispose()

    assert deleted.state == "deleted" and replay == deleted
    assert vectors.deleted_documents == [(base_id, row.document_id)]
    assert vectors.points == ()
    assert not version_root.exists()
