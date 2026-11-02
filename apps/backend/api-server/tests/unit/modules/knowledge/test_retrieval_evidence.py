import base64
from datetime import UTC, datetime
from io import BytesIO
from pathlib import PurePosixPath
from uuid import UUID

import pytest

from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore
from src.modules.knowledge.integrations.qdrant import KnowledgeCandidate
from src.modules.knowledge.retrieval.evidence import hydrate_visual_parts, project_candidates
from src.modules.knowledge.retrieval.profile import KnowledgeRetrievalProfileV1
from src.modules.knowledge.retrieval.snapshot import SnapshotDocumentVersion, build_snapshot

BASE = UUID("00000000-0000-0000-0000-000000000001")
DOC = UUID("00000000-0000-0000-0000-000000000002")
VERSION = UUID("00000000-0000-0000-0000-000000000003")
POINT = UUID("00000000-0000-0000-0000-000000000004")


def snapshot():
    return build_snapshot(
        [BASE],
        [
            SnapshotDocumentVersion(
                knowledge_base_id=BASE,
                knowledge_base_name="合成知识库",
                document_id=DOC,
                document_name="合成桥梁.pdf",
                version_id=VERSION,
                artifact_manifest_sha256="a" * 64,
                published_at=datetime(2026, 9, 15, tzinfo=UTC),
            )
        ],
    )


def candidate(
    *, version: UUID = VERSION, content: str = "桥梁跨度为 12 米。"
) -> KnowledgeCandidate:
    return KnowledgeCandidate(
        point_id=POINT,
        knowledge_base_id=BASE,
        document_id=DOC,
        version_id=version,
        point_kind="text_chunk",
        page_index=0,
        content=content,
        retrieval_branches=("text_dense", "text_sparse"),
    )


def test_projection_uses_catalog_names_bounded_excerpt_and_stable_key() -> None:
    profile = KnowledgeRetrievalProfileV1(excerpt_max_chars=20)
    projected = project_candidates(
        snapshot(), (candidate(content="桥梁跨度为 12 米。" * 10),), profile
    )
    assert projected[0].safe.knowledge_base_name == "合成知识库"
    assert projected[0].safe.document_name == "合成桥梁.pdf"
    assert projected[0].safe.page_index == 0
    assert len(projected[0].safe.excerpt) <= 20
    assert projected[0].safe.retrieval_branches == ("text_dense", "text_sparse")
    again = project_candidates(snapshot(), (candidate(content="桥梁跨度为 12 米。" * 10),), profile)
    assert projected[0].safe.evidence_key == again[0].safe.evidence_key


def test_projection_exposes_full_source_page_range_for_merged_evidence() -> None:
    merged = KnowledgeCandidate(
        point_id=POINT,
        knowledge_base_id=BASE,
        document_id=DOC,
        version_id=VERSION,
        point_kind="text_chunk",
        page_index=8,
        page_range=(8, 9),
        content="The table continues on the next page.",
        retrieval_branches=("text_dense",),
    )

    projected = project_candidates(snapshot(), (merged,), KnowledgeRetrievalProfileV1())

    assert projected[0].safe.page_index == 8
    assert projected[0].safe.page_range == (8, 9)
    assert projected[0].safe.model_dump(by_alias=True)["pageRange"] == (8, 9)


def test_projection_rejects_cross_snapshot_candidate() -> None:
    with pytest.raises(ValueError):
        project_candidates(
            snapshot(), (candidate(version=UUID(int=99)),), KnowledgeRetrievalProfileV1()
        )


@pytest.mark.asyncio
async def test_verified_visual_bytes_appear_only_in_private_visual_part(tmp_path) -> None:
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    pixel = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFgAI/ScL/nwAAAABJRU5ErkJggg=="
    )
    ids = ArtifactIds(BASE, DOC, VERSION)
    record = store.write_immutable(ids, PurePosixPath("mineru/visual.png"), BytesIO(pixel))
    initial = store.write_manifest(ids, (record,))
    from src.modules.knowledge.artifacts.manifest import write_publication_manifest

    manifest = write_publication_manifest(store, ids, initial.sha256, ())
    frozen = build_snapshot(
        [BASE],
        [
            SnapshotDocumentVersion(
                knowledge_base_id=BASE,
                knowledge_base_name="合成知识库",
                document_id=DOC,
                document_name="合成桥梁.pdf",
                version_id=VERSION,
                artifact_manifest_sha256=manifest.sha256,
                published_at=datetime(2026, 9, 15, tzinfo=UTC),
            )
        ],
    )
    visual_candidate = KnowledgeCandidate(
        point_id=POINT,
        knowledge_base_id=BASE,
        document_id=DOC,
        version_id=VERSION,
        point_kind="image",
        page_index=0,
        content="合成图片",
        asset_refs=(str(record.relative_path),),
        asset_sha256=(record.sha256,),
        retrieval_branches=("multimodal_dense",),
    )
    projected = project_candidates(frozen, (visual_candidate,), KnowledgeRetrievalProfileV1())
    hydrated, limitations = await hydrate_visual_parts(
        frozen, (visual_candidate,), projected, store, KnowledgeRetrievalProfileV1()
    )
    assert limitations == ()
    assert hydrated[0].visual is not None
    assert base64.b64decode(hydrated[0].visual.data_base64) == pixel
    assert hydrated[0].safe.mime_type == "image/png"
    assert "dataBase64" not in hydrated[0].safe.model_dump_json(by_alias=True)
