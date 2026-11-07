from __future__ import annotations

import json
from io import BytesIO
from pathlib import PurePosixPath
from uuid import UUID

from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore, _filesystem_path
from src.modules.knowledge.enums import IngestionStage, SourceKind
from src.modules.knowledge.ingestion.checkpoints import CheckpointArtifact, IngestionCheckpoint
from src.modules.knowledge.ingestion.pipeline import PipelineJob
from src.modules.knowledge.representation.mineru import (
    MinerUArtifactLoader,
    MinerUSourceLoader,
    _table_merge_owner_ordinals,
    _text_merge_owner_ordinals,
)


def test_mineru_source_loader_uses_only_manifest_verified_local_artifacts(tmp_path) -> None:
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=4096)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    source = store.write_immutable(
        ids, PurePosixPath("source/original.docx"), BytesIO(b"verified office bytes")
    )
    manifest = store.write_manifest(ids, (source,))
    job = PipelineJob(
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        stage=IngestionStage.SOURCE_PREPARED,
        attempt=1,
        checkpoint_json={"artifactManifestSha256": manifest.sha256},
        candidate_canonical_id=ids.version_id,
        source_revision_id=UUID(int=5),
        generation=UUID(int=6),
        source_kind=SourceKind.LOCAL_FILE,
        display_name="document.pdf",
    )
    segments = MinerUSourceLoader(store).load_files(job)
    assert len(segments) == 1
    assert segments[0].path == _filesystem_path(
        store.version_root(ids) / "source" / "original.docx"
    )
    assert segments[0].path.read_bytes() == b"verified office bytes"
    assert segments[0].data_id == source.sha256[:32]


def test_source_descriptor_supports_actual_sdk_reads_past_windows_max_path(tmp_path):
    test_mineru_source_loader_uses_only_manifest_verified_local_artifacts(
        tmp_path / ("long-source-location-" * 6) / ("nested-source-location-" * 6)
    )


def test_source_binary_verification_does_not_materialize_the_whole_file(tmp_path, monkeypatch):
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=4096)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    source = store.write_immutable(
        ids, PurePosixPath("source/original.pdf"), BytesIO(b"verified source")
    )
    manifest = store.write_manifest(ids, (source,))
    job = PipelineJob(
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        source_revision_id=UUID(int=5),
        candidate_canonical_id=ids.version_id,
        stage=IngestionStage.SOURCE_PREPARED,
        attempt=1,
        generation=UUID(int=6),
        checkpoint_json={"artifactManifestSha256": manifest.sha256},
        source_kind=SourceKind.LOCAL_FILE,
        display_name="source.pdf",
    )
    loader = MinerUSourceLoader(store)
    original_read = loader._read

    def metadata_only(ids, record):
        assert not record.relative_path.startswith("source/"), (
            "source binaries must be verified by streaming"
        )
        return original_read(ids, record)

    monkeypatch.setattr(loader, "_read", metadata_only)
    assert loader.load_files(job)[0].path.read_bytes() == b"verified source"
    assert loader.load_prepared_artifacts(job)


def test_mineru_source_loader_selects_official_html_model(tmp_path) -> None:
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=4096)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    source = store.write_immutable(
        ids, PurePosixPath("source/original.html"), BytesIO(b"<html><body>beam</body></html>")
    )
    manifest = store.write_manifest(ids, (source,))
    job = PipelineJob(
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        stage=IngestionStage.SOURCE_PREPARED,
        attempt=1,
        checkpoint_json={"artifactManifestSha256": manifest.sha256},
        display_name="beam.html",
        candidate_canonical_id=ids.version_id,
        source_revision_id=UUID(int=5),
        generation=UUID(int=6),
        source_kind=SourceKind.LOCAL_FILE,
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
                                {"localPageIndex": 0, "originalPageIndex": 4, "coreOwner": False},
                                {"localPageIndex": 1, "originalPageIndex": 5, "coreOwner": True},
                            ],
                        }
                    ]
                }
            ).encode()
        ),
    )
    manifest = store.write_manifest(ids, (segment, metadata))
    job = PipelineJob(
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        stage=IngestionStage.SOURCE_PREPARED,
        attempt=1,
        checkpoint_json={"artifactManifestSha256": manifest.sha256},
        candidate_canonical_id=ids.version_id,
        source_revision_id=UUID(int=5),
        generation=UUID(int=6),
        source_kind=SourceKind.LOCAL_FILE,
        display_name="document.pdf",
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
        ids, PurePosixPath("mineru/segment-a/extracted/assets/image.png"), BytesIO(b"png bytes")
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
        stage=IngestionStage.ARTIFACTS_SAVED,
        attempt=1,
        checkpoint_json={},
        candidate_canonical_id=ids.version_id,
        source_revision_id=UUID(int=5),
        generation=UUID(int=6),
        source_kind=SourceKind.LOCAL_FILE,
        display_name="document.pdf",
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
                        {"type": "title", "content": {"title_content": "Beam", "level": "1"}},
                        {"type": "paragraph", "content": [{"c": "Verified content", "t": "text"}]},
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
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        stage=IngestionStage.ARTIFACTS_SAVED,
        attempt=1,
        checkpoint_json={},
        source_kind=SourceKind.WEB_PAGE,
        candidate_canonical_id=ids.version_id,
        source_revision_id=UUID(int=5),
        generation=UUID(int=6),
        display_name="document.pdf",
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
                    {"type": "table", "page_idx": 1, "bbox": [100, 100, 900, 300], "img_path": ""},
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
                                        {"type": "table_body", "lines": [], "lines_deleted": True}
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
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        stage=IngestionStage.ARTIFACTS_SAVED,
        attempt=1,
        checkpoint_json={},
        display_name="document.pdf",
        candidate_canonical_id=ids.version_id,
        source_revision_id=UUID(int=5),
        generation=UUID(int=6),
        source_kind=SourceKind.LOCAL_FILE,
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
            b'[{"type":"table","page_idx":0,"bbox":[100,500,900,900],"table_body":"<table><tr><td>42</td></tr></table>"},{"type":"table","page_idx":1,"bbox":[100,100,900,300],"img_path":""}]'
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
                                        {"type": "table_body", "lines": [], "lines_deleted": True}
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
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        stage=IngestionStage.ARTIFACTS_SAVED,
        attempt=1,
        checkpoint_json={},
        display_name="document.pdf",
        candidate_canonical_id=ids.version_id,
        source_revision_id=UUID(int=5),
        generation=UUID(int=6),
        source_kind=SourceKind.LOCAL_FILE,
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
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        stage=IngestionStage.ARTIFACTS_SAVED,
        attempt=1,
        checkpoint_json={},
        display_name="document.pdf",
        candidate_canonical_id=ids.version_id,
        source_revision_id=UUID(int=5),
        generation=UUID(int=6),
        source_kind=SourceKind.LOCAL_FILE,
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
                    {"type": "text", "bbox": [60, 80, 540, 160], "lines": [], "lines_deleted": True}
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
                                {"localPageIndex": 0, "originalPageIndex": 4, "coreOwner": False},
                                {"localPageIndex": 1, "originalPageIndex": 5, "coreOwner": True},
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
            b'[{"type":"text","page_idx":0,"text":"overlap"},{"type":"text","page_idx":1,"text":"owner"}]'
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
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        stage=IngestionStage.ARTIFACTS_SAVED,
        attempt=1,
        checkpoint_json={"artifactManifestSha256": manifest.sha256},
        candidate_canonical_id=ids.version_id,
        source_revision_id=UUID(int=5),
        generation=UUID(int=6),
        source_kind=SourceKind.LOCAL_FILE,
        display_name="document.pdf",
    )
    restored = MinerUArtifactLoader(store).load(job, checkpoint)
    assert restored.representations[0].page_map == {0: 4, 1: 5}
    assert restored.representations[0].core_original_pages == frozenset({5})


def test_mineru_artifact_loader_restores_webpage_markdown_without_content_list(tmp_path) -> None:
    root = tmp_path / "knowledge"
    store = ArtifactStore(root, max_source_bytes=4096)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    markdown = store.write_immutable(
        ids, PurePosixPath("mineru/web-a/extracted/full.md"), BytesIO(b"# Beam\n\nVerified content")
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
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        stage=IngestionStage.ARTIFACTS_SAVED,
        attempt=1,
        checkpoint_json={},
        source_kind=SourceKind.WEB_PAGE,
        candidate_canonical_id=ids.version_id,
        source_revision_id=UUID(int=5),
        generation=UUID(int=6),
        display_name="document.pdf",
    )
    restored = MinerUArtifactLoader(store).load(job, checkpoint)
    assert restored.representations[0].source_format == "derived"
    assert restored.representations[0].blocks == [
        {"type": "text", "markdown": "# Beam\n\nVerified content"}
    ]
    local_html = PipelineJob(
        id=job.id,
        knowledge_base_id=job.knowledge_base_id,
        document_id=job.document_id,
        stage=job.stage,
        attempt=job.attempt,
        checkpoint_json=job.checkpoint_json,
        source_kind=SourceKind.LOCAL_FILE,
        display_name="beam.html",
        candidate_canonical_id=job.candidate_canonical_id,
        source_revision_id=UUID(int=5),
        generation=UUID(int=6),
    )
    assert MinerUArtifactLoader(store).load(local_html, checkpoint).representations
