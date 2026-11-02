from __future__ import annotations

from io import BytesIO
from pathlib import PurePosixPath
from uuid import UUID

from src.modules.knowledge.artifacts import manifest
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore


def test_publication_manifest_binds_source_and_derived_assets(tmp_path) -> None:
    assert hasattr(manifest, "write_publication_manifest"), (
        "immutable publication manifest is missing"
    )
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=3))
    source = store.commit_source(
        ids, store.stage_source(UUID(int=4), BytesIO(b"synthetic source"), ".pdf")
    )
    initial = store.write_manifest(ids, (source,))
    image = store.write_immutable(
        ids, PurePosixPath("mineru/images/figure.png"), BytesIO(b"synthetic figure")
    )
    publication = manifest.write_publication_manifest(store, ids, initial.sha256, (image,))
    records = manifest.read_publication_manifest(store, ids, publication.sha256)
    assert {record.relative_path for record in records} == {
        source.relative_path,
        image.relative_path,
    }
    with store.open_verified(store.reference(ids, source)) as stream:
        assert stream.read() == b"synthetic source"
