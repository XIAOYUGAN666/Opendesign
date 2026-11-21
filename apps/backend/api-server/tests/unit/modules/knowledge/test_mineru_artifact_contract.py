from io import BytesIO
from pathlib import PurePosixPath
from uuid import UUID

import pytest

from src.modules.knowledge.artifacts.archive import ArchiveExtractionError
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore
from src.modules.knowledge.enums import IngestionStage, SourceKind
from src.modules.knowledge.ingestion.checkpoints import CheckpointArtifact, IngestionCheckpoint
from src.modules.knowledge.ingestion.errors import PipelineStageFailure
from src.modules.knowledge.ingestion.pipeline import PipelineJob
from src.modules.knowledge.ingestion.stages.normalize import MinerUNormalizer
from src.modules.knowledge.ingestion.stages.parse import MinerUParseStage
from src.modules.knowledge.representation.formats import FORMATS
from src.modules.knowledge.representation.html import read_html_source
from src.modules.knowledge.representation.mineru import MinerUArtifactLoader
from src.modules.knowledge.representation.native import project_html_source
from src.modules.knowledge.retrieval.contracts import UnknownLocation, WebLocation


def load_artifacts(tmp_path, suffix, files):
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=64 * 1024)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    records = tuple(
        store.write_immutable(
            ids, PurePosixPath("mineru/segment/extracted") / name, BytesIO(contents)
        )
        for name, contents in files.items()
    )
    checkpoint = IngestionCheckpoint(
        stage=IngestionStage.ARTIFACTS_SAVED,
        artifacts=tuple(
            CheckpointArtifact(
                relative_path=str(record.relative_path),
                size_bytes=record.size_bytes,
                sha256=record.sha256,
            )
            for record in records
        ),
    )
    job = PipelineJob(
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        candidate_canonical_id=ids.version_id,
        source_revision_id=UUID(int=5),
        generation=UUID(int=6),
        source_kind=SourceKind.LOCAL_FILE,
        display_name="source" + suffix,
        stage=IngestionStage.ARTIFACTS_SAVED,
        checkpoint_json={},
        attempt=1,
    )
    return MinerUArtifactLoader(store).load(job, checkpoint)


@pytest.mark.parametrize("capability", FORMATS, ids=lambda item: item.extension)
def test_provider_primary_artifact_for_every_supported_input(tmp_path, capability):
    if capability.family == "html":
        result = load_artifacts(
            tmp_path,
            capability.extension,
            {
                "main.html": b"<main><h2>Design</h2><p>Beam column</p></main>",
                "full.md": b"auxiliary Markdown must not be selected",
            },
        )
        representation = result.representations[0]
        assert representation.source_file == "main.html"
        assert [block["text"] for block in representation.blocks] == ["Design", "Beam column"]
        assert representation.blocks[0]["text_level"] == 2
        assert representation.page_map == {}
    else:
        result = load_artifacts(
            tmp_path,
            capability.extension,
            {
                "source_content_list.json": b'[{"type":"text","text":"Beam column","page_idx":0}]',
                "source_content_list_v2.json": b'[[{"type":"text","text":"Auxiliary"}]]',
            },
        )
        (representation,) = result.representations
        assert representation.source_file == "source_content_list.json"
        assert representation.blocks[0]["text"] == "Beam column"
        assert representation.page_map == {0: 0}


@pytest.mark.parametrize("suffix", [".pdf", ".html"])
def test_markdown_without_primary_artifact_is_rejected(tmp_path, suffix):
    with pytest.raises(PipelineStageFailure):
        load_artifacts(tmp_path, suffix, {"full.md": b"readable but missing primary artifact"})


def test_html_uses_extracted_dom_and_grounds_only_verified_original_fragment(tmp_path):
    result = load_artifacts(
        tmp_path,
        ".html",
        {
            "main.html": b'<h2 id="provider-id">Design</h2><p id="invented">Other</p>'
            b"<table><tr><th>Span</th><td>12 m</td></tr></table>"
        },
    )
    blocks = MinerUNormalizer(UUID(int=3), result.assets).normalize(result.representations).blocks
    original = read_html_source(b'<nav>Original navigation</nav><h2 id="original-id">Design</h2>')
    _, bodies = project_html_source(original, blocks)
    assert [body.block.type for body in bodies] == ["title", "text", "table"]
    assert bodies[0].location == WebLocation(kind="web", fragment="original-id")
    assert bodies[1].location == UnknownLocation(kind="unknown")
    assert "12 m" in bodies[2].block.text


def test_v1_primary_gives_normalized_regions_and_nested_headings(tmp_path):
    result = load_artifacts(
        tmp_path,
        ".pdf",
        {
            "content_list.json": b"["
            b'{"type":"text","text":"Design","text_level":1,"page_idx":0},'
            b'{"type":"text","text":"Steel","text_level":2,"page_idx":0},'
            b'{"type":"text","text":"Use bracing","page_idx":1,"bbox":[80,100,900,220]},'
            b'{"type":"text","text":"Page only","page_idx":1}]'
        },
    )
    blocks = MinerUNormalizer(UUID(int=3), result.assets).normalize(result.representations).blocks
    assert blocks[2].section_path == ("Design", "Steel")
    assert blocks[2].page_index == 1
    assert blocks[2].bbox == (80, 100, 900, 220)
    assert blocks[2].bbox_coordinate_space == "normalized_1000"
    assert blocks[3].page_index == 1
    assert blocks[3].bbox is None


def test_same_media_path_in_two_segments_resolves_to_its_own_result(tmp_path):
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=64 * 1024)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    files = {
        f"mineru/{segment}/extracted/{path}": contents
        for segment in ("first", "second")
        for path, contents in {
            "content_list.json": b'[{"type":"image","page_idx":0,"img_path":"images/figure.png"}]',
            "images/figure.png": segment.encode(),
        }.items()
    }
    records = [
        store.write_immutable(ids, PurePosixPath(name), BytesIO(content))
        for name, content in files.items()
    ]
    checkpoint = IngestionCheckpoint(
        stage=IngestionStage.ARTIFACTS_SAVED,
        artifacts=tuple(
            CheckpointArtifact(
                relative_path=str(record.relative_path),
                size_bytes=record.size_bytes,
                sha256=record.sha256,
            )
            for record in records
        ),
    )
    job = PipelineJob(
        id=UUID(int=4),
        knowledge_base_id=ids.knowledge_base_id,
        document_id=ids.document_id,
        candidate_canonical_id=ids.version_id,
        source_revision_id=UUID(int=5),
        generation=UUID(int=6),
        source_kind=SourceKind.LOCAL_FILE,
        display_name="source.pdf",
        stage=IngestionStage.ARTIFACTS_SAVED,
        checkpoint_json={},
        attempt=1,
    )
    result = MinerUArtifactLoader(store).load(job, checkpoint)
    blocks = (
        MinerUNormalizer(ids.version_id, result.assets).normalize(result.representations).blocks
    )
    assert [block.asset_refs[0].relative_path for block in blocks] == [
        "mineru/first/extracted/images/figure.png",
        "mineru/second/extracted/images/figure.png",
    ]


def test_parse_stage_can_accept_primary_artifact_without_auxiliary_markdown(tmp_path):
    from src.modules.knowledge.artifacts.manifest import ArtifactRecord

    path = tmp_path / "content_list.json"
    content = b'[{"type":"text","text":"Beam column"}]'
    path.write_bytes(content)
    import hashlib

    record = ArtifactRecord(
        PurePosixPath(path.name),
        "application/json",
        "mineru",
        len(content),
        hashlib.sha256(content).hexdigest(),
    )
    try:
        MinerUParseStage._validate_output(tmp_path, (record,), is_webpage=False)
    except ArchiveExtractionError as error:
        pytest.fail(str(error))
