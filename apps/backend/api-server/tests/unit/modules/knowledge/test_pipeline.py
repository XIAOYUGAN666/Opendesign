from __future__ import annotations

import asyncio
import json
import os
from dataclasses import replace
from datetime import UTC, datetime
from io import BytesIO
from pathlib import PurePosixPath
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from src.infrastructure.app_factory import create_app
from src.infrastructure.database.session import create_session_factory
from src.modules.knowledge.artifacts.manifest import ArtifactRecord
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore
from src.modules.knowledge.composition import DenseEmbedding, KnowledgeIntegrations, SparseEmbedding
from src.modules.knowledge.enums import IngestionStage, PointKind, SourceKind
from src.modules.knowledge.ingestion.checkpoints import CheckpointArtifact, IngestionCheckpoint
from src.modules.knowledge.ingestion.pipeline import (
    ChunkingPipelineStageRunner,
    CoverageIncompleteError,
    CoverageSummary,
    CoverageVerifier,
    DefaultPipelineStageRunner,
    EmbeddingPipelineStageRunner,
    IndexingPipelineStageRunner,
    KnowledgePipeline,
    MinerUArtifactLoader,
    MinerUPipelineStageRunner,
    MinerUSourceLoader,
    NormalizationPipelineStageRunner,
    PipelineAdvance,
    PipelineArtifactLoader,
    PipelineCheckpointVerifier,
    PipelineJob,
    PipelineStageFailure,
    _table_merge_owner_ordinals,
    _text_merge_owner_ordinals,
    compose_knowledge_worker,
)
from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunk
from src.modules.knowledge.ingestion.stages.coverage import CoverageEntry, CoverageLedger
from src.modules.knowledge.ingestion.stages.embed import (
    EmbeddingBatch,
    EmbeddingRecoveryCache,
    EmbeddingStageResult,
    update_embedding_coverage,
)
from src.modules.knowledge.ingestion.stages.indexing import (
    IndexingResult,
    IndexingSource,
    build_knowledge_points,
    update_indexing_coverage,
)
from src.modules.knowledge.ingestion.stages.normalize import NormalizedBlock, TextFormat
from src.modules.knowledge.ingestion.stages.parse import MinerUStageResult
from src.modules.knowledge.ingestion.worker import KnowledgeWorker
from src.modules.knowledge.integrations.qdrant import (
    KnowledgePayload,
    KnowledgePoint,
    PointVerification,
    SparseVectorValues,
)
from tests.unit.infrastructure.test_settings import make_settings


class _Pipeline:
    def __init__(self) -> None:
        self.calls: list[UUID] = []
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def run(self, job_id: UUID) -> None:
        self.calls.append(job_id)
        self.started.set()
        await self.release.wait()


@pytest.mark.asyncio
async def test_worker_deduplicates_enqueue_and_stops_gracefully() -> None:
    pipeline = _Pipeline()
    worker = KnowledgeWorker(
        pipeline,
        concurrency=1,
        recovery_loader=lambda: _ready(()),
        shutdown_grace_seconds=1,
    )
    job_id = UUID(int=1)

    await worker.start()
    await worker.enqueue(job_id)
    await worker.enqueue(job_id)
    await asyncio.wait_for(pipeline.started.wait(), timeout=1)
    pipeline.release.set()
    await worker.stop()

    assert pipeline.calls == [job_id]
    with pytest.raises(RuntimeError, match="not accepting"):
        await worker.enqueue(UUID(int=2))


@pytest.mark.asyncio
async def test_retry_generation_is_not_lost_while_old_attempt_is_scheduled(monkeypatch) -> None:
    pipeline = _Pipeline()
    worker = KnowledgeWorker(
        pipeline, concurrency=1, recovery_loader=lambda: _ready(()), shutdown_grace_seconds=1
    )
    current = UUID(int=1)

    async def generation(_job_id):
        return current

    monkeypatch.setattr(worker, "_current_generation", generation)
    job_id = UUID(int=9)
    await worker.start()
    await worker.enqueue(job_id)
    await asyncio.wait_for(pipeline.started.wait(), timeout=1)
    current = UUID(int=2)
    await worker.enqueue(job_id)
    pipeline.release.set()
    await asyncio.wait_for(worker.wait_idle(), timeout=1)
    await worker.stop()
    assert pipeline.calls == [job_id, job_id]


@pytest.mark.asyncio
async def test_recovery_enqueues_every_authoritative_nonterminal_job_once() -> None:
    pipeline = _Pipeline()
    pipeline.release.set()
    ids = (UUID(int=1), UUID(int=2), UUID(int=1))
    worker = KnowledgeWorker(
        pipeline,
        concurrency=2,
        recovery_loader=lambda: _ready(ids),
        shutdown_grace_seconds=1,
    )

    await worker.start()
    recovered = await worker.recover_nonterminal()
    await worker.wait_idle()
    await worker.stop()

    assert recovered == 2
    assert sorted(pipeline.calls, key=str) == [UUID(int=1), UUID(int=2)]


@pytest.mark.asyncio
async def test_worker_resumes_deletions_before_ingestion_jobs() -> None:
    order = []
    pipeline = _Pipeline()
    pipeline.release.set()

    async def recover_deletions():
        order.append("deletions")
        return 1

    async def recover_ingestions():
        order.append("ingestions")
        return ()

    worker = KnowledgeWorker(
        pipeline,
        recovery_loader=recover_ingestions,
        deletion_recovery=recover_deletions,
    )
    await worker.start()
    await worker.recover_nonterminal()
    await worker.stop()

    assert order == ["deletions", "ingestions"]


async def _ready(ids: tuple[UUID, ...]) -> tuple[UUID, ...]:
    return ids


class _LifecycleWorker:
    def __init__(self) -> None:
        self.calls: list[str] = []

    async def start(self) -> None:
        self.calls.append("start")

    async def recover_nonterminal(self) -> int:
        self.calls.append("recover")
        return 0

    async def stop(self) -> None:
        self.calls.append("stop")


def test_app_lifespan_starts_recovers_and_stops_injected_worker(tmp_path) -> None:
    worker = _LifecycleWorker()
    app = create_app(make_settings(api_server_data_dir=str(tmp_path)), knowledge_worker=worker)

    async def healthy() -> None:
        return None

    app.state.database_health_check = healthy
    with TestClient(app):
        assert worker.calls == ["start", "recover"]
    assert worker.calls == ["start", "recover", "stop"]


def test_production_composition_builds_one_worker_over_existing_integrations(tmp_path) -> None:
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=4096)
    session_factory = create_session_factory(make_settings())
    integrations = KnowledgeIntegrations(object(), object(), object(), object(), object())

    worker = compose_knowledge_worker(
        session_factory,
        store,
        integrations,
        concurrency=2,
    )

    assert isinstance(worker, KnowledgeWorker)
    assert worker.session_factory is session_factory
    assert worker.concurrency == 2
    assert isinstance(worker.pipeline, KnowledgePipeline)
    assert isinstance(worker.pipeline.runner, DefaultPipelineStageRunner)


@pytest.mark.asyncio
async def test_default_pipeline_runner_routes_each_persisted_stage_to_its_owner() -> None:
    advances = {
        IngestionStage.SOURCE_PREPARED: PipelineAdvance(
            IngestionStage.ARTIFACTS_SAVED,
            60,
            IngestionCheckpoint(stage=IngestionStage.ARTIFACTS_SAVED),
        ),
        IngestionStage.ARTIFACTS_SAVED: PipelineAdvance(
            IngestionStage.NORMALIZED,
            70,
            IngestionCheckpoint(stage=IngestionStage.NORMALIZED),
        ),
        IngestionStage.NORMALIZED: PipelineAdvance(
            IngestionStage.CHUNKED,
            75,
            IngestionCheckpoint(stage=IngestionStage.CHUNKED),
        ),
        IngestionStage.CHUNKED: PipelineAdvance(
            IngestionStage.EMBEDDED,
            85,
            IngestionCheckpoint(stage=IngestionStage.EMBEDDED),
        ),
        IngestionStage.EMBEDDED: PipelineAdvance(
            IngestionStage.QDRANT_STAGED,
            92,
            IngestionCheckpoint(stage=IngestionStage.QDRANT_STAGED),
        ),
    }

    class _StageOwner:
        def __init__(self) -> None:
            self.calls = []

        async def advance(self, job):
            self.calls.append(job.stage)
            return advances[job.stage]

    owners = [_StageOwner() for _ in range(5)]
    runner = DefaultPipelineStageRunner(*owners)
    stages = tuple(advances)
    for stage in stages:
        await runner.advance(
            PipelineJob(
                UUID(int=10),
                UUID(int=1),
                UUID(int=2),
                UUID(int=3),
                stage,
                1,
                {},
            )
        )
    assert [owner.calls for owner in owners] == [[stage] for stage in stages]


def test_checkpoint_verifier_rejects_tampered_artifact_before_resume(tmp_path) -> None:
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=1024)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    record = store.write_immutable(ids, PurePosixPath("derived/blocks.jsonl"), BytesIO(b"safe\n"))
    checkpoint = IngestionCheckpoint(
        stage=IngestionStage.NORMALIZED,
        artifacts=(
            CheckpointArtifact(
                relative_path=str(record.relative_path),
                size_bytes=record.size_bytes,
                sha256=record.sha256,
            ),
        ),
    )
    job = PipelineJob(
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        version_id=ids.version_id,
        stage=IngestionStage.NORMALIZED,
        attempt=1,
        checkpoint_json={"pipelineStages": {"normalized": checkpoint.model_dump(mode="json")}},
    )
    verifier = PipelineCheckpointVerifier(store)
    verifier.validate(job)

    path = store.version_root(ids) / record.relative_path
    os.chmod(path, 0o600)
    path.write_bytes(b"unsafe\n")
    with pytest.raises(PipelineStageFailure, match="artifact_integrity_failed"):
        verifier.validate(job)


def test_checkpoint_verifier_requires_one_hash_matching_embedding_cache(tmp_path) -> None:
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=1024)
    cache = EmbeddingRecoveryCache(root)
    cache_record = cache.write(UUID(int=4), "version", EmbeddingBatch())
    checkpoint = IngestionCheckpoint(
        stage=IngestionStage.EMBEDDED,
        embedding_cache_sha256=cache_record.sha256,
    )
    job = PipelineJob(
        id=UUID(int=4),
        knowledge_base_id=UUID(int=1),
        document_id=UUID(int=2),
        version_id=UUID(int=3),
        stage=IngestionStage.EMBEDDED,
        attempt=1,
        checkpoint_json={"pipelineStages": {"embedded": checkpoint.model_dump(mode="json")}},
    )
    verifier = PipelineCheckpointVerifier(store)
    verifier.validate(job)

    cache_record.path.write_bytes(b"tampered")
    with pytest.raises(PipelineStageFailure, match="artifact_integrity_failed"):
        verifier.validate(job)


def test_checkpoint_verifier_does_not_require_deleted_cache_after_coverage(tmp_path) -> None:
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=1024)
    cache = EmbeddingRecoveryCache(root)
    cache_record = cache.write(UUID(int=4), "version", EmbeddingBatch())
    embedded = IngestionCheckpoint(
        stage=IngestionStage.EMBEDDED,
        embedding_cache_sha256=cache_record.sha256,
    )
    verified = IngestionCheckpoint(stage=IngestionStage.COVERAGE_VERIFIED)
    cache_record.path.unlink()
    job = PipelineJob(
        id=UUID(int=4),
        knowledge_base_id=UUID(int=1),
        document_id=UUID(int=2),
        version_id=UUID(int=3),
        stage=IngestionStage.COVERAGE_VERIFIED,
        attempt=1,
        checkpoint_json={
            "pipelineStages": {
                "embedded": embedded.model_dump(mode="json"),
                "coverage_verified": verified.model_dump(mode="json"),
            }
        },
    )

    PipelineCheckpointVerifier(store).validate(job)


def test_pipeline_artifact_loader_restores_canonical_blocks_chunks_and_coverage(tmp_path) -> None:
    block, chunk, _point, ledger, _embeddings, _verification = _coverage_fixture()
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=4096)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    payloads = {
        "derived/normalized-blocks.jsonl": block.model_dump_json().encode() + b"\n",
        "derived/chunks.jsonl": chunk.model_dump_json().encode() + b"\n",
        "manifests/coverage.chunked.json": ledger.model_dump_json().encode() + b"\n",
    }
    artifacts = []
    for name, payload in payloads.items():
        record = store.write_immutable(ids, PurePosixPath(name), BytesIO(payload))
        artifacts.append(
            CheckpointArtifact(
                relative_path=name,
                size_bytes=record.size_bytes,
                sha256=record.sha256,
            )
        )
    checkpoint = IngestionCheckpoint(stage=IngestionStage.CHUNKED, artifacts=tuple(artifacts))
    job = PipelineJob(
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        version_id=ids.version_id,
        stage=IngestionStage.CHUNKED,
        attempt=1,
        checkpoint_json={},
    )

    restored = PipelineArtifactLoader(store).load_chunked(job, checkpoint)

    assert restored.blocks == (block,)
    assert restored.chunks == (chunk,)
    assert restored.ledger == ledger


class _ResumeOnlyParseStage:
    def __init__(self, result: MinerUStageResult) -> None:
        self.result = result
        self.calls: list[tuple[UUID, ArtifactIds]] = []

    async def resume(self, job_id: UUID, ids: ArtifactIds, *, generation=None) -> MinerUStageResult:
        self.calls.append((job_id, ids))
        return self.result

    async def run_files(self, job_id, ids, segments, *, generation=None):
        self.file_call = (job_id, ids, segments)
        return self.result

    async def run_webpage(self, job_id, ids, source, *, generation=None):
        self.web_call = (job_id, ids, source)
        return self.result


@pytest.mark.asyncio
async def test_mineru_pipeline_runner_resumes_without_source_and_checkpoints_all_artifacts() -> (
    None
):
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    records = (
        ArtifactRecord(
            PurePosixPath("mineru/a/raw-result.zip"), "application/zip", "mineru", 4, "a" * 64
        ),
        ArtifactRecord(
            PurePosixPath("manifests/mineru.json"), "application/json", "manifests", 8, "b" * 64
        ),
    )
    stage = _ResumeOnlyParseStage(MinerUStageResult("b" * 64, records))
    runner = MinerUPipelineStageRunner(stage)
    job = PipelineJob(
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        version_id=ids.version_id,
        stage=IngestionStage.MINERU_PROCESSING,
        attempt=1,
        checkpoint_json={},
    )

    advance = await runner.advance(job)

    assert stage.calls == [(job.id, ids)]
    assert advance.next_stage is IngestionStage.ARTIFACTS_SAVED
    assert advance.progress == 60
    assert advance.checkpoint.counts == {"artifactCount": 2}
    assert tuple(item.relative_path for item in advance.checkpoint.artifacts) == (
        "mineru/a/raw-result.zip",
        "manifests/mineru.json",
    )


def test_mineru_source_loader_uses_only_manifest_verified_local_artifacts(tmp_path) -> None:
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=4096)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    source = store.write_immutable(
        ids,
        PurePosixPath("source/original.docx"),
        BytesIO(b"verified office bytes"),
    )
    manifest = store.write_manifest(ids, (source,))
    job = PipelineJob(
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        version_id=ids.version_id,
        stage=IngestionStage.SOURCE_PREPARED,
        attempt=1,
        checkpoint_json={"artifactManifestSha256": manifest.sha256},
    )

    segments = MinerUSourceLoader(store).load_files(job)

    assert len(segments) == 1
    assert segments[0].path == store.version_root(ids) / "source" / "original.docx"
    assert segments[0].data_id == source.sha256[:32]


def test_mineru_source_loader_selects_official_html_model(tmp_path) -> None:
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=4096)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    source = store.write_immutable(
        ids,
        PurePosixPath("source/original.html"),
        BytesIO(b"<html><body>beam</body></html>"),
    )
    manifest = store.write_manifest(ids, (source,))
    job = PipelineJob(
        UUID(int=4),
        ids.knowledge_base_id,
        ids.document_id,
        ids.version_id,
        IngestionStage.SOURCE_PREPARED,
        1,
        {"artifactManifestSha256": manifest.sha256},
        display_name="beam.html",
    )

    segment = MinerUSourceLoader(store).load_files(job)[0]

    assert segment.model == "html"


def test_mineru_source_loader_restores_segment_page_ownership_from_manifest(tmp_path) -> None:
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=4096)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    segment = store.write_immutable(
        ids, PurePosixPath("derived/segments/segment-a.pdf"), BytesIO(b"pdf")
    )
    metadata = store.write_immutable(
        ids,
        PurePosixPath("derived/source-segments.json"),
        BytesIO(
            json.dumps(
                {
                    "segments": [
                        {
                            "id": "segment-a",
                            "artifact": str(segment.relative_path),
                            "sizeBytes": segment.size_bytes,
                            "sha256": segment.sha256,
                            "pageMap": [
                                {
                                    "localPageIndex": 0,
                                    "originalPageIndex": 4,
                                    "coreOwner": False,
                                },
                                {
                                    "localPageIndex": 1,
                                    "originalPageIndex": 5,
                                    "coreOwner": True,
                                },
                            ],
                        }
                    ]
                }
            ).encode()
        ),
    )
    manifest = store.write_manifest(ids, (segment, metadata))
    job = PipelineJob(
        UUID(int=4),
        ids.knowledge_base_id,
        ids.document_id,
        ids.version_id,
        IngestionStage.SOURCE_PREPARED,
        1,
        {"artifactManifestSha256": manifest.sha256},
    )

    ownership = MinerUSourceLoader(store).load_page_ownership(job)

    assert ownership == {"segment-a": ({0: 4, 1: 5}, frozenset({5}))}


def test_mineru_artifact_loader_restores_content_list_and_verified_asset(tmp_path) -> None:
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=4096)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    content = store.write_immutable(
        ids,
        PurePosixPath("mineru/segment-a/extracted/document_content_list.json"),
        BytesIO(b'[{"type":"image","page_idx":0,"img_path":"assets/image.png"}]'),
    )
    asset = store.write_immutable(
        ids,
        PurePosixPath("mineru/segment-a/extracted/assets/image.png"),
        BytesIO(b"png bytes"),
    )
    checkpoint = IngestionCheckpoint(
        stage=IngestionStage.ARTIFACTS_SAVED,
        artifacts=tuple(
            CheckpointArtifact(
                relative_path=str(record.relative_path),
                size_bytes=record.size_bytes,
                sha256=record.sha256,
            )
            for record in (content, asset)
        ),
    )
    job = PipelineJob(
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        version_id=ids.version_id,
        stage=IngestionStage.ARTIFACTS_SAVED,
        attempt=1,
        checkpoint_json={},
    )

    restored = MinerUArtifactLoader(store).load(job, checkpoint)

    assert restored.representations[0].segment_id == "segment-a"
    assert restored.representations[0].page_map == {0: 0}
    assert restored.representations[0].core_original_pages == frozenset({0})
    assert restored.assets["assets/image.png"].sha256 == asset.sha256
    assert restored.assets["assets/image.png"].relative_path == str(asset.relative_path)


def test_mineru_artifact_loader_flattens_page_grouped_structured_content(tmp_path) -> None:
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=4096)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    content = store.write_immutable(
        ids,
        PurePosixPath("mineru/web-a/extracted/content_list.json"),
        BytesIO(
            json.dumps(
                [
                    [
                        {
                            "type": "title",
                            "content": {"title_content": "Beam", "level": "1"},
                        },
                        {
                            "type": "paragraph",
                            "content": [{"c": "Verified content", "t": "text"}],
                        },
                    ]
                ]
            ).encode()
        ),
    )
    checkpoint = IngestionCheckpoint(
        stage=IngestionStage.ARTIFACTS_SAVED,
        artifacts=(
            CheckpointArtifact(
                relative_path=str(content.relative_path),
                size_bytes=content.size_bytes,
                sha256=content.sha256,
            ),
        ),
    )
    job = PipelineJob(
        UUID(int=4),
        ids.knowledge_base_id,
        ids.document_id,
        ids.version_id,
        IngestionStage.ARTIFACTS_SAVED,
        1,
        {},
        source_kind=SourceKind.WEB_PAGE,
    )

    restored = MinerUArtifactLoader(store).load(job, checkpoint)

    representation = restored.representations[0]
    assert representation.source_format == "content_list_v2"
    assert [block["page_idx"] for block in representation.blocks] == [0, 0]
    assert representation.page_map == {0: 0}
    assert representation.core_original_pages == frozenset({0})


def test_mineru_artifact_loader_links_only_middle_marked_cross_page_table(tmp_path) -> None:
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=4096)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    content = store.write_immutable(
        ids,
        PurePosixPath("mineru/segment-a/extracted/document_content_list.json"),
        BytesIO(
            json.dumps(
                [
                    {
                        "type": "table",
                        "page_idx": 0,
                        "bbox": [100, 500, 900, 900],
                        "table_body": "<table><tr><td>Grade</td><td>42</td></tr></table>",
                    },
                    {
                        "type": "table",
                        "page_idx": 1,
                        "bbox": [100, 100, 900, 300],
                        "img_path": "",
                    },
                ]
            ).encode()
        ),
    )
    middle = store.write_immutable(
        ids,
        PurePosixPath("mineru/segment-a/extracted/document_middle.json"),
        BytesIO(
            json.dumps(
                {
                    "pdf_info": [
                        {
                            "page_idx": 0,
                            "page_size": [600, 800],
                            "para_blocks": [
                                {"type": "table", "bbox": [60, 400, 540, 720], "blocks": []}
                            ],
                        },
                        {
                            "page_idx": 1,
                            "page_size": [600, 800],
                            "para_blocks": [
                                {
                                    "type": "table",
                                    "bbox": [60, 80, 540, 240],
                                    "blocks": [
                                        {
                                            "type": "table_body",
                                            "lines": [],
                                            "lines_deleted": True,
                                        }
                                    ],
                                }
                            ],
                        },
                    ]
                }
            ).encode()
        ),
    )
    checkpoint = IngestionCheckpoint(
        stage=IngestionStage.ARTIFACTS_SAVED,
        artifacts=tuple(
            CheckpointArtifact(
                relative_path=str(record.relative_path),
                size_bytes=record.size_bytes,
                sha256=record.sha256,
            )
            for record in (content, middle)
        ),
    )
    job = PipelineJob(
        UUID(int=4),
        ids.knowledge_base_id,
        ids.document_id,
        ids.version_id,
        IngestionStage.ARTIFACTS_SAVED,
        1,
        {},
        display_name="document.pdf",
    )

    loaded = MinerUArtifactLoader(store).load(job, checkpoint)

    assert loaded.representations[0].table_merge_owner_ordinals == {1: 0}


def test_mineru_cloud_layout_json_is_used_as_official_middle_equivalent(tmp_path) -> None:
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=4096)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    content = store.write_immutable(
        ids,
        PurePosixPath("mineru/segment-a/extracted/document_content_list.json"),
        BytesIO(
            b'[{"type":"table","page_idx":0,"bbox":[100,500,900,900],'
            b'"table_body":"<table><tr><td>42</td></tr></table>"},'
            b'{"type":"table","page_idx":1,"bbox":[100,100,900,300],"img_path":""}]'
        ),
    )
    layout = store.write_immutable(
        ids,
        PurePosixPath("mineru/segment-a/extracted/layout.json"),
        BytesIO(
            json.dumps(
                {
                    "pdf_info": [
                        {
                            "page_idx": 0,
                            "page_size": [600, 800],
                            "para_blocks": [{"type": "table", "bbox": [60, 400, 540, 720]}],
                        },
                        {
                            "page_idx": 1,
                            "page_size": [600, 800],
                            "para_blocks": [
                                {
                                    "type": "table",
                                    "bbox": [60, 80, 540, 240],
                                    "blocks": [
                                        {
                                            "type": "table_body",
                                            "lines": [],
                                            "lines_deleted": True,
                                        }
                                    ],
                                }
                            ],
                        },
                    ]
                }
            ).encode()
        ),
    )
    checkpoint = IngestionCheckpoint(
        stage=IngestionStage.ARTIFACTS_SAVED,
        artifacts=tuple(
            CheckpointArtifact(
                relative_path=str(record.relative_path),
                size_bytes=record.size_bytes,
                sha256=record.sha256,
            )
            for record in (content, layout)
        ),
    )
    job = PipelineJob(
        UUID(int=4),
        ids.knowledge_base_id,
        ids.document_id,
        ids.version_id,
        IngestionStage.ARTIFACTS_SAVED,
        1,
        {},
        display_name="document.pdf",
    )

    loaded = MinerUArtifactLoader(store).load(job, checkpoint)

    assert loaded.representations[0].table_merge_owner_ordinals == {1: 0}


def test_partially_deleted_middle_table_cannot_silently_link_unmerged_rows() -> None:
    content = [
        {
            "type": "table",
            "page_idx": 0,
            "bbox": [100, 500, 900, 900],
            "table_body": "<table><tr><td>42</td></tr></table>",
        },
        {"type": "table", "page_idx": 1, "bbox": [100, 100, 900, 300]},
    ]
    layout = {
        "pdf_info": [
            {
                "page_idx": 0,
                "page_size": [600, 800],
                "para_blocks": [{"type": "table", "bbox": [60, 400, 540, 720]}],
            },
            {
                "page_idx": 1,
                "page_size": [600, 800],
                "para_blocks": [
                    {
                        "type": "table",
                        "bbox": [60, 80, 540, 240],
                        "blocks": [
                            {"type": "table_body", "lines": [], "lines_deleted": True},
                            {"type": "table_footnote", "lines": [{"spans": ["unmerged"]}]},
                        ],
                    }
                ],
            },
        ]
    }

    assert _table_merge_owner_ordinals(content, layout) == {}


def test_mineru_loader_links_deleted_cross_page_paragraph_to_previous_text(tmp_path) -> None:
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=4096)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    content = store.write_immutable(
        ids,
        PurePosixPath("mineru/segment-a/extracted/document_content_list_v2.json"),
        BytesIO(
            json.dumps(
                [
                    [
                        {
                            "type": "paragraph",
                            "bbox": [100, 800, 900, 900],
                            "content": {"paragraph_content": ["Merged next-page wording."]},
                        }
                    ],
                    [
                        {
                            "type": "paragraph",
                            "bbox": [100, 100, 900, 200],
                            "content": {"paragraph_content": []},
                        }
                    ],
                ]
            ).encode()
        ),
    )
    layout = store.write_immutable(
        ids,
        PurePosixPath("mineru/segment-a/extracted/layout.json"),
        BytesIO(
            json.dumps(
                {
                    "pdf_info": [
                        {
                            "page_idx": 0,
                            "page_size": [600, 800],
                            "para_blocks": [
                                {
                                    "type": "text",
                                    "bbox": [60, 640, 540, 720],
                                    "lines": [
                                        {
                                            "spans": [
                                                {
                                                    "type": "text",
                                                    "content": "Merged next-page wording.",
                                                    "cross_page": True,
                                                }
                                            ]
                                        }
                                    ],
                                }
                            ],
                        },
                        {
                            "page_idx": 1,
                            "page_size": [600, 800],
                            "para_blocks": [
                                {
                                    "type": "text",
                                    "bbox": [60, 80, 540, 160],
                                    "lines": [],
                                    "lines_deleted": True,
                                }
                            ],
                        },
                    ]
                }
            ).encode()
        ),
    )
    checkpoint = IngestionCheckpoint(
        stage=IngestionStage.ARTIFACTS_SAVED,
        artifacts=tuple(
            CheckpointArtifact(
                relative_path=str(record.relative_path),
                size_bytes=record.size_bytes,
                sha256=record.sha256,
            )
            for record in (content, layout)
        ),
    )
    job = PipelineJob(
        UUID(int=4),
        ids.knowledge_base_id,
        ids.document_id,
        ids.version_id,
        IngestionStage.ARTIFACTS_SAVED,
        1,
        {},
        display_name="document.pdf",
    )

    loaded = MinerUArtifactLoader(store).load(job, checkpoint)

    assert loaded.representations[0].text_merge_owner_ordinals == {1: 0}


def test_deleted_text_without_owner_cross_page_span_is_not_treated_as_merged() -> None:
    content = [
        {
            "type": "text",
            "page_idx": 0,
            "bbox": [100, 800, 900, 900],
            "text": "Only previous-page wording.",
        },
        {"type": "text", "page_idx": 1, "bbox": [100, 100, 900, 200], "text": ""},
    ]
    layout = {
        "pdf_info": [
            {
                "page_idx": 0,
                "page_size": [600, 800],
                "para_blocks": [
                    {
                        "type": "text",
                        "bbox": [60, 640, 540, 720],
                        "lines": [
                            {"spans": [{"type": "text", "content": "Only previous-page wording."}]}
                        ],
                    }
                ],
            },
            {
                "page_idx": 1,
                "page_size": [600, 800],
                "para_blocks": [
                    {
                        "type": "text",
                        "bbox": [60, 80, 540, 160],
                        "lines": [],
                        "lines_deleted": True,
                    }
                ],
            },
        ]
    }

    assert _text_merge_owner_ordinals(content, layout) == {}


def test_mineru_artifact_loader_applies_segment_page_ownership(tmp_path) -> None:
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=4096)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    segment = store.write_immutable(
        ids, PurePosixPath("derived/segments/segment-a.pdf"), BytesIO(b"pdf")
    )
    metadata = store.write_immutable(
        ids,
        PurePosixPath("derived/source-segments.json"),
        BytesIO(
            json.dumps(
                {
                    "segments": [
                        {
                            "id": "segment-a",
                            "artifact": str(segment.relative_path),
                            "sizeBytes": segment.size_bytes,
                            "sha256": segment.sha256,
                            "pageMap": [
                                {
                                    "localPageIndex": 0,
                                    "originalPageIndex": 4,
                                    "coreOwner": False,
                                },
                                {
                                    "localPageIndex": 1,
                                    "originalPageIndex": 5,
                                    "coreOwner": True,
                                },
                            ],
                        }
                    ]
                }
            ).encode()
        ),
    )
    manifest = store.write_manifest(ids, (segment, metadata))
    content = store.write_immutable(
        ids,
        PurePosixPath("mineru/segment-a/extracted/document_content_list.json"),
        BytesIO(
            b'[{"type":"text","page_idx":0,"text":"overlap"},'
            b'{"type":"text","page_idx":1,"text":"owner"}]'
        ),
    )
    checkpoint = IngestionCheckpoint(
        stage=IngestionStage.ARTIFACTS_SAVED,
        artifacts=(
            CheckpointArtifact(
                relative_path=str(content.relative_path),
                size_bytes=content.size_bytes,
                sha256=content.sha256,
            ),
        ),
    )
    job = PipelineJob(
        UUID(int=4),
        ids.knowledge_base_id,
        ids.document_id,
        ids.version_id,
        IngestionStage.ARTIFACTS_SAVED,
        1,
        {"artifactManifestSha256": manifest.sha256},
    )

    restored = MinerUArtifactLoader(store).load(job, checkpoint)

    assert restored.representations[0].page_map == {0: 4, 1: 5}
    assert restored.representations[0].core_original_pages == frozenset({5})


def test_mineru_artifact_loader_restores_webpage_markdown_without_content_list(tmp_path) -> None:
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=4096)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    markdown = store.write_immutable(
        ids,
        PurePosixPath("mineru/web-a/extracted/full.md"),
        BytesIO(b"# Beam\n\nVerified content"),
    )
    checkpoint = IngestionCheckpoint(
        stage=IngestionStage.ARTIFACTS_SAVED,
        artifacts=(
            CheckpointArtifact(
                relative_path=str(markdown.relative_path),
                size_bytes=markdown.size_bytes,
                sha256=markdown.sha256,
            ),
        ),
    )
    job = PipelineJob(
        UUID(int=4),
        ids.knowledge_base_id,
        ids.document_id,
        ids.version_id,
        IngestionStage.ARTIFACTS_SAVED,
        1,
        {},
        source_kind=SourceKind.WEB_PAGE,
    )

    restored = MinerUArtifactLoader(store).load(job, checkpoint)

    assert restored.representations[0].source_format == "derived"
    assert restored.representations[0].blocks == [
        {"type": "text", "markdown": "# Beam\n\nVerified content"}
    ]

    local_html = job.__class__(
        job.id,
        job.knowledge_base_id,
        job.document_id,
        job.version_id,
        job.stage,
        job.attempt,
        job.checkpoint_json,
        source_kind=SourceKind.LOCAL_FILE,
        display_name="beam.html",
    )
    assert MinerUArtifactLoader(store).load(local_html, checkpoint).representations


@pytest.mark.asyncio
async def test_normalization_pipeline_runner_writes_immutable_recovery_artifacts(tmp_path) -> None:
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=4096)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    content = store.write_immutable(
        ids,
        PurePosixPath("mineru/segment-a/extracted/document_content_list.json"),
        BytesIO(b'[{"type":"text","page_idx":0,"text":"beam"}]'),
    )
    artifact = CheckpointArtifact(
        relative_path=str(content.relative_path),
        size_bytes=content.size_bytes,
        sha256=content.sha256,
    )
    saved = IngestionCheckpoint(
        stage=IngestionStage.ARTIFACTS_SAVED,
        artifacts=(artifact,),
        counts={"artifactCount": 1},
    )
    job = PipelineJob(
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        version_id=ids.version_id,
        stage=IngestionStage.ARTIFACTS_SAVED,
        attempt=1,
        checkpoint_json={"pipelineStages": {"artifacts_saved": saved.model_dump(mode="json")}},
    )

    advance = await NormalizationPipelineStageRunner(store).advance(job)

    assert advance.next_stage is IngestionStage.NORMALIZED
    assert advance.checkpoint.counts["blockCount"] == 1
    paths = {item.relative_path for item in advance.checkpoint.artifacts}
    assert "derived/normalized-blocks.jsonl" in paths
    assert "manifests/coverage.json" in paths
    assert "manifests/normalization.json" in paths
    assert str(content.relative_path) in paths


@pytest.mark.asyncio
async def test_chunking_pipeline_runner_restores_normalized_state_and_checkpoints_chunks(
    tmp_path,
) -> None:
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=4096)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    block, _chunk, _point, ledger, _embeddings, _verification = _coverage_fixture()
    blocks_record = store.write_immutable(
        ids,
        PurePosixPath("derived/normalized-blocks.jsonl"),
        BytesIO(block.model_dump_json().encode() + b"\n"),
    )
    coverage_record = store.write_immutable(
        ids,
        PurePosixPath("manifests/coverage.json"),
        BytesIO(ledger.model_dump_json().encode() + b"\n"),
    )
    checkpoint = IngestionCheckpoint(
        stage=IngestionStage.NORMALIZED,
        artifacts=tuple(
            CheckpointArtifact(
                relative_path=str(record.relative_path),
                size_bytes=record.size_bytes,
                sha256=record.sha256,
            )
            for record in (blocks_record, coverage_record)
        ),
        counts={"blockCount": 1},
    )
    job = PipelineJob(
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        version_id=ids.version_id,
        stage=IngestionStage.NORMALIZED,
        attempt=1,
        checkpoint_json={"pipelineStages": {"normalized": checkpoint.model_dump(mode="json")}},
    )

    advance = await ChunkingPipelineStageRunner(store).advance(job)

    assert advance.next_stage is IngestionStage.CHUNKED
    assert advance.checkpoint.counts == {"blockCount": 1, "chunkCount": 1}
    paths = {item.relative_path for item in advance.checkpoint.artifacts}
    assert "derived/chunks.jsonl" in paths
    assert "manifests/coverage.chunked.json" in paths
    assert "manifests/chunking.json" in paths


class _FakeEmbeddingStage:
    def __init__(self, result: EmbeddingStageResult) -> None:
        self.result = result
        self.calls = []

    async def embed(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return self.result


@pytest.mark.asyncio
async def test_embedding_pipeline_runner_persists_cache_hash_and_updated_coverage(tmp_path) -> None:
    block, chunk, _point, ledger, embeddings, _verification = _coverage_fixture()
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=8192)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    records = []
    for name, payload in {
        "derived/normalized-blocks.jsonl": block.model_dump_json().encode() + b"\n",
        "derived/chunks.jsonl": chunk.model_dump_json().encode() + b"\n",
        "manifests/coverage.chunked.json": ledger.model_dump_json().encode() + b"\n",
    }.items():
        records.append(store.write_immutable(ids, PurePosixPath(name), BytesIO(payload)))
    checkpoint = IngestionCheckpoint(
        stage=IngestionStage.CHUNKED,
        artifacts=tuple(
            CheckpointArtifact(
                relative_path=str(record.relative_path),
                size_bytes=record.size_bytes,
                sha256=record.sha256,
            )
            for record in records
        ),
        counts={"blockCount": 1, "chunkCount": 1},
    )
    job = PipelineJob(
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        version_id=ids.version_id,
        stage=IngestionStage.CHUNKED,
        attempt=1,
        checkpoint_json={"pipelineStages": {"chunked": checkpoint.model_dump(mode="json")}},
    )
    cache_record = EmbeddingRecoveryCache(root).write(job.id, "version", embeddings)
    stage = _FakeEmbeddingStage(EmbeddingStageResult(embeddings, cache_record, reused=False))

    advance = await EmbeddingPipelineStageRunner(store, stage).advance(job)

    assert advance.next_stage is IngestionStage.EMBEDDED
    assert advance.checkpoint.embedding_cache_sha256 == cache_record.sha256
    assert advance.checkpoint.vector_names == ("text_dense", "text_sparse")
    assert stage.calls[0][1]["cached"] == cache_record
    assert "manifests/coverage.embedded.json" in {
        item.relative_path for item in advance.checkpoint.artifacts
    }


class _FakeIndexingSourceLoader:
    def __init__(self, source: IndexingSource) -> None:
        self.source = source

    async def load(self, job):
        return self.source


class _FakeIndexingStage:
    def __init__(self, result: IndexingResult) -> None:
        self.result = result

    async def index(self, source, chunks, blocks, embeddings):
        self.call = (source, chunks, blocks, embeddings)
        return self.result


class _FakeVectorStore:
    def __init__(self, verification) -> None:
        self.verification = verification
        self.calls = []

    async def verify_points(self, knowledge_base_id, point_ids):
        self.calls.append((knowledge_base_id, point_ids))
        return self.verification


@pytest.mark.asyncio
async def test_indexing_pipeline_runner_checkpoints_verified_qdrant_points(tmp_path) -> None:
    block, chunk, point, ledger, embeddings, verification = _coverage_fixture()
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=16384)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    records = []
    for name, payload in {
        "derived/normalized-blocks.jsonl": block.model_dump_json().encode() + b"\n",
        "derived/chunks.jsonl": chunk.model_dump_json().encode() + b"\n",
        "manifests/coverage.embedded.json": ledger.model_dump_json().encode() + b"\n",
    }.items():
        records.append(store.write_immutable(ids, PurePosixPath(name), BytesIO(payload)))
    cache_record = EmbeddingRecoveryCache(root).write(UUID(int=4), "version", embeddings)
    checkpoint = IngestionCheckpoint(
        stage=IngestionStage.EMBEDDED,
        artifacts=tuple(
            CheckpointArtifact(
                relative_path=str(record.relative_path),
                size_bytes=record.size_bytes,
                sha256=record.sha256,
            )
            for record in records
        ),
        counts={"blockCount": 1, "chunkCount": 1},
        vector_names=("text_dense", "text_sparse"),
        embedding_cache_sha256=cache_record.sha256,
    )
    job = PipelineJob(
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        version_id=ids.version_id,
        stage=IngestionStage.EMBEDDED,
        attempt=1,
        checkpoint_json={"pipelineStages": {"embedded": checkpoint.model_dump(mode="json")}},
    )
    source = point.payload
    indexing_source = IndexingSource(
        knowledge_base_id=source.knowledge_base_id,
        document_id=source.document_id,
        version_id=source.version_id,
        source_kind=source.source_kind,
        source_filename=source.source_filename,
        source_mime_type=source.source_mime_type,
        source_sha256=source.source_sha256,
        created_at=source.created_at,
    )

    advance = await IndexingPipelineStageRunner(
        store,
        _FakeIndexingStage(IndexingResult((point,), verification)),
        _FakeIndexingSourceLoader(indexing_source),
    ).advance(job)

    assert advance.next_stage is IngestionStage.QDRANT_STAGED
    assert advance.checkpoint.point_ids == (point.point_id,)
    assert advance.checkpoint.counts["pointCount"] == 1
    assert "manifests/coverage.indexed.json" in {
        item.relative_path for item in advance.checkpoint.artifacts
    }


@pytest.mark.asyncio
async def test_indexing_pipeline_runner_reverifies_coverage_deletes_cache_then_publishes(
    tmp_path,
) -> None:
    block, chunk, _point, ledger, embeddings, _verification = _coverage_fixture()
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=16384)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    indexing_source = IndexingSource(
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        version_id=ids.version_id,
        source_kind=SourceKind.LOCAL_FILE,
        source_filename="beam.pdf",
        source_mime_type="application/pdf",
        source_sha256="b" * 64,
        created_at=datetime(2026, 9, 12, tzinfo=UTC),
    )
    points = build_knowledge_points(indexing_source, (chunk,), (block,), embeddings)
    verification = PointVerification(
        verified_ids=tuple(item.point_id for item in points),
        vector_names={item.point_id: frozenset(item.vectors) for item in points},
        version_ids={item.point_id: ids.version_id for item in points},
    )
    embedded = update_embedding_coverage(ledger, (chunk,), (block,), embeddings)
    indexed = update_indexing_coverage(embedded, points)
    records = []
    for name, payload in {
        "derived/normalized-blocks.jsonl": block.model_dump_json().encode() + b"\n",
        "derived/chunks.jsonl": chunk.model_dump_json().encode() + b"\n",
        "manifests/coverage.indexed.json": indexed.model_dump_json().encode() + b"\n",
    }.items():
        records.append(store.write_immutable(ids, PurePosixPath(name), BytesIO(payload)))
    from src.modules.knowledge.management import prepare_initial_snapshot

    records.append(prepare_initial_snapshot(store, ids, points, (block,)))
    source_manifest = store.write_manifest(ids, ())
    cache_record = EmbeddingRecoveryCache(root).write(UUID(int=4), "version", embeddings)
    checkpoint = IngestionCheckpoint(
        stage=IngestionStage.QDRANT_STAGED,
        artifacts=tuple(
            CheckpointArtifact(
                relative_path=str(record.relative_path),
                size_bytes=record.size_bytes,
                sha256=record.sha256,
            )
            for record in records
        ),
        counts={"blockCount": 1, "chunkCount": 1, "pointCount": len(points)},
        vector_names=("text_dense", "text_sparse"),
        point_ids=tuple(item.point_id for item in points),
        embedding_cache_sha256=cache_record.sha256,
    )
    job = PipelineJob(
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        version_id=ids.version_id,
        stage=IngestionStage.QDRANT_STAGED,
        attempt=1,
        checkpoint_json={
            "artifactManifestSha256": source_manifest.sha256,
            "pipelineStages": {"qdrant_staged": checkpoint.model_dump(mode="json")},
        },
    )
    vector_store = _FakeVectorStore(verification)
    runner = IndexingPipelineStageRunner(
        store,
        _FakeIndexingStage(IndexingResult(points, verification)),
        _FakeIndexingSourceLoader(indexing_source),
        vector_store=vector_store,
    )

    verified = await runner.advance(job)

    assert verified.next_stage is IngestionStage.COVERAGE_VERIFIED
    assert verified.checkpoint.embedding_cache_sha256 is None
    assert not cache_record.path.exists()
    assert vector_store.calls == [(ids.knowledge_base_id, tuple(item.point_id for item in points))]

    publish_job = replace(
        job,
        stage=IngestionStage.COVERAGE_VERIFIED,
        checkpoint_json={
            "pipelineStages": {"coverage_verified": verified.checkpoint.model_dump(mode="json")}
        },
    )
    published = await runner.advance(publish_job)
    assert published.next_stage is IngestionStage.PUBLISHED
    assert published.publication == CoverageSummary(1, 1, len(points))


@pytest.mark.asyncio
async def test_mineru_pipeline_runner_submits_manifest_verified_source_once(tmp_path) -> None:
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=4096)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    source = store.write_immutable(
        ids, PurePosixPath("source/original.docx"), BytesIO(b"verified office bytes")
    )
    manifest = store.write_manifest(ids, (source,))
    records = (
        ArtifactRecord(
            PurePosixPath("manifests/mineru.json"),
            "application/json",
            "manifests",
            8,
            "b" * 64,
        ),
    )
    stage = _ResumeOnlyParseStage(MinerUStageResult("b" * 64, records))
    job = PipelineJob(
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        version_id=ids.version_id,
        stage=IngestionStage.SOURCE_PREPARED,
        attempt=1,
        checkpoint_json={"artifactManifestSha256": manifest.sha256},
    )

    advance = await MinerUPipelineStageRunner(stage, MinerUSourceLoader(store)).advance(job)

    assert stage.file_call[0:2] == (job.id, ids)
    assert stage.file_call[2][0].path == store.version_root(ids) / "source" / "original.docx"
    assert advance.next_stage is IngestionStage.ARTIFACTS_SAVED


def _coverage_fixture():
    block = NormalizedBlock(
        block_id=UUID(int=10),
        source_format="content_list",
        source_pointer="/segment/content/0",
        type="text",
        reading_order=0,
        text="beam",
        text_format=TextFormat.PLAIN,
        raw_block={"type": "text", "text": "beam"},
        raw_block_sha256="a" * 64,
    )
    chunk = KnowledgeChunk(
        chunk_id=UUID(int=11),
        block_ids=(block.block_id,),
        ordinal=0,
        content="beam",
        text_format=TextFormat.PLAIN,
        token_count=1,
    )
    point = KnowledgePoint(
        point_id=UUID(int=12),
        vectors={
            "text_dense": (1.0,) + (0.0,) * 1535,
            "text_sparse": SparseVectorValues(indices=(1,), values=(1.0,)),
        },
        payload=KnowledgePayload(
            knowledge_base_id=UUID(int=1),
            document_id=UUID(int=2),
            version_id=UUID(int=3),
            source_kind=SourceKind.LOCAL_FILE,
            point_kind=PointKind.TEXT_CHUNK,
            block_id=block.block_id,
            block_ids=(block.block_id,),
            chunk_id=chunk.chunk_id,
            content="beam",
            source_filename="beam.pdf",
            source_mime_type="application/pdf",
            source_sha256="b" * 64,
            raw_block={"type": "text", "text": "beam"},
            raw_block_sha256=block.raw_block_sha256,
            created_at=datetime(2026, 9, 12, tzinfo=UTC),
        ),
    )
    ledger = CoverageLedger(
        entries=(
            CoverageEntry(
                source_pointer=block.source_pointer,
                raw_block_sha256=block.raw_block_sha256,
                normalized_block_ids=(block.block_id,),
                chunk_ids=(chunk.chunk_id,),
                qdrant_point_ids=(point.point_id,),
                vector_names=("text_dense", "text_sparse"),
            ),
        )
    )
    embeddings = EmbeddingBatch(
        text_dense=(
            DenseEmbedding(
                attribution_id=chunk.chunk_id,
                model="text-embedding-3-small",
                dimensions=1536,
                input_sha256="c" * 64,
                values=(1.0,) + (0.0,) * 1535,
            ),
        ),
        text_sparse=(
            SparseEmbedding(
                attribution_id=chunk.chunk_id,
                model="Qdrant/bm25",
                tokenizer_version="fastembed-0.8.0",
                input_sha256="c" * 64,
                indices=(1,),
                values=(1.0,),
            ),
        ),
    )
    verification = PointVerification(
        verified_ids=(point.point_id,),
        vector_names={point.point_id: frozenset(point.vectors)},
        version_ids={point.point_id: UUID(int=3)},
    )
    return block, chunk, point, ledger, embeddings, verification


def test_coverage_gate_accepts_complete_exact_model_and_vector_evidence() -> None:
    block, chunk, point, ledger, embeddings, verification = _coverage_fixture()
    summary = CoverageVerifier().verify(
        version_id=UUID(int=3),
        ledger=ledger,
        blocks=(block,),
        chunks=(chunk,),
        points=(point,),
        embeddings=embeddings,
        verification=verification,
        artifacts_verified=True,
    )
    assert (summary.block_count, summary.chunk_count, summary.point_count) == (1, 1, 1)


def test_coverage_gate_accepts_pure_image_without_text_chunks() -> None:
    block, _, point, ledger, _, _ = _coverage_fixture()
    block = block.model_copy(update={"type": "image", "text": None, "text_format": None})
    values = (1.0,) + (0.0,) * 767
    point = replace(
        point,
        vectors={"multimodal_dense": values},
        payload=point.payload.model_copy(
            update={"point_kind": PointKind.IMAGE, "chunk_id": None, "content": None}
        ),
    )
    ledger = ledger.model_copy(
        update={
            "entries": (
                ledger.entries[0].model_copy(
                    update={"chunk_ids": (), "vector_names": ("multimodal_dense",)}
                ),
            )
        }
    )
    embeddings = EmbeddingBatch(
        multimodal_dense=(
            DenseEmbedding(
                attribution_id=block.block_id,
                model="google/gemini-embedding-2",
                dimensions=768,
                input_sha256="c" * 64,
                values=values,
            ),
        )
    )
    summary = CoverageVerifier().verify(
        version_id=UUID(int=3),
        ledger=ledger,
        blocks=(block,),
        chunks=(),
        points=(point,),
        embeddings=embeddings,
        verification=PointVerification(
            verified_ids=(point.point_id,),
            vector_names={point.point_id: frozenset(point.vectors)},
            version_ids={point.point_id: UUID(int=3)},
        ),
        artifacts_verified=True,
    )
    assert summary.point_count == 1 and summary.chunk_count == 1


def test_coverage_gate_accepts_only_hash_accounted_empty_mineru_text_without_point() -> None:
    block, chunk, point, ledger, embeddings, verification = _coverage_fixture()
    empty = NormalizedBlock(
        block_id=UUID(int=4),
        source_format="content_list",
        source_pointer="/segment/content_list.json/empty",
        type="text",
        reading_order=2,
        text="",
        raw_block={"type": "text", "text": ""},
        raw_block_sha256="e" * 64,
    )
    empty_entry = CoverageEntry(
        source_pointer=empty.source_pointer,
        raw_block_sha256=empty.raw_block_sha256,
        normalized_block_ids=(empty.block_id,),
        warnings=("empty_source_text",),
        coverage_status="complete",
    )
    accounted = ledger.model_copy(update={"entries": ledger.entries + (empty_entry,)})
    summary = CoverageVerifier().verify(
        version_id=UUID(int=3),
        ledger=accounted,
        blocks=(block, empty),
        chunks=(chunk,),
        points=(point,),
        embeddings=embeddings,
        verification=verification,
        artifacts_verified=True,
    )
    assert (summary.block_count, summary.chunk_count, summary.point_count) == (2, 1, 1)
    disguised_content = empty.model_copy(
        update={"raw_block": {"type": "text", "text": "hidden content"}}
    )
    with pytest.raises(CoverageIncompleteError, match="coverage_incomplete"):
        CoverageVerifier().verify(
            version_id=UUID(int=3),
            ledger=accounted,
            blocks=(block, disguised_content),
            chunks=(chunk,),
            points=(point,),
            embeddings=embeddings,
            verification=verification,
            artifacts_verified=True,
        )


def test_coverage_gate_rejects_unindexed_boundary_and_wrong_model() -> None:
    block, chunk, point, ledger, embeddings, verification = _coverage_fixture()
    incomplete = ledger.model_copy(
        update={"entries": (ledger.entries[0].model_copy(update={"qdrant_point_ids": ()}),)}
    )
    with pytest.raises(CoverageIncompleteError, match="coverage_incomplete"):
        CoverageVerifier().verify(
            version_id=UUID(int=3),
            ledger=incomplete,
            blocks=(block,),
            chunks=(chunk,),
            points=(point,),
            embeddings=embeddings,
            verification=verification,
            artifacts_verified=True,
        )
    wrong = embeddings.model_copy(
        update={"text_dense": (embeddings.text_dense[0].model_copy(update={"model": "wrong"}),)}
    )
    with pytest.raises(CoverageIncompleteError, match="coverage_incomplete"):
        CoverageVerifier().verify(
            version_id=UUID(int=3),
            ledger=ledger,
            blocks=(block,),
            chunks=(chunk,),
            points=(point,),
            embeddings=wrong,
            verification=verification,
            artifacts_verified=True,
        )
