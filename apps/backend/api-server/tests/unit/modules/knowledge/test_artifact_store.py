from __future__ import annotations

import io
import os
from pathlib import PurePosixPath
from uuid import uuid4

import pytest

from src.modules.knowledge.artifacts.store import (
    ArtifactIds,
    ArtifactStore,
    ArtifactStoreError,
)


class ChunkOnly(io.BytesIO):
    def read(self, size: int = -1) -> bytes:
        if size < 0:
            raise AssertionError("artifact writes must remain bounded")
        return super().read(size)


def _ids() -> ArtifactIds:
    return ArtifactIds(uuid4(), uuid4(), uuid4())


def test_stage_commit_and_verified_open_are_streaming_and_immutable(tmp_path) -> None:
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    job_id = uuid4()
    staged = store.stage_source(job_id, ChunkOnly(b"streamed"), ".pdf")
    assert staged.size_bytes == 8
    ids = _ids()
    record = store.commit_source(ids, staged)
    assert record.relative_path == PurePosixPath("source/original.pdf")
    with store.open_verified(store.reference(ids, record)) as source:
        assert source.read() == b"streamed"
    with pytest.raises(ArtifactStoreError, match="immutable"):
        store.write_immutable(ids, PurePosixPath("source/original.pdf"), io.BytesIO(b"replace"))


def test_empty_oversized_and_disk_budget_fail_without_partial_file(tmp_path) -> None:
    store = ArtifactStore(
        tmp_path / "knowledge",
        max_source_bytes=4,
        free_bytes=lambda _path: 8,
        reserve_multiplier=3,
    )
    job_id = uuid4()
    with pytest.raises(ArtifactStoreError):
        store.stage_source(job_id, ChunkOnly(b""), ".pdf")
    with pytest.raises(ArtifactStoreError):
        store.stage_source(job_id, ChunkOnly(b"12345"), ".pdf")
    with pytest.raises(ArtifactStoreError, match="disk budget"):
        store.stage_source(job_id, ChunkOnly(b"1234"), ".pdf")
    assert not list((tmp_path / "knowledge" / "staging" / str(job_id)).glob("*.partial"))


def test_detects_source_mutation_during_streaming_copy(tmp_path) -> None:
    source_path = tmp_path / "source.pdf"
    source_path.write_bytes(b"original")
    source = source_path.open("rb")

    class MutatingReader:
        name = source.name

        def fileno(self) -> int:
            return source.fileno()

        def tell(self) -> int:
            return source.tell()

        def seek(self, offset: int, whence: int = 0) -> int:
            return source.seek(offset, whence)

        def read(self, size: int = -1) -> bytes:
            chunk = source.read(size)
            if chunk:
                source_path.write_bytes(b"changed-size")
            return chunk

    try:
        store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
        with pytest.raises(ArtifactStoreError, match="changed"):
            store.stage_source(uuid4(), MutatingReader(), ".pdf")  # type: ignore[arg-type]
    finally:
        source.close()


def test_rejects_symlink_and_non_regular_source_handles(tmp_path) -> None:
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    target = tmp_path / "target.pdf"
    target.write_bytes(b"target")
    link = tmp_path / "link.pdf"
    try:
        link.symlink_to(target)
    except OSError:
        pass
    else:
        with link.open("rb") as source, pytest.raises(ArtifactStoreError, match="links"):
            store.stage_source(uuid4(), source, ".pdf")

    read_fd, write_fd = os.pipe()
    os.close(write_fd)
    with os.fdopen(read_fd, "rb") as source, pytest.raises(ArtifactStoreError, match="regular"):
        store.stage_source(uuid4(), source, ".pdf")


def test_delete_rechecks_exact_version_tree(tmp_path) -> None:
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = _ids()
    record = store.write_immutable(ids, PurePosixPath("derived/chunks.jsonl"), ChunkOnly(b"{}\n"))
    assert record.size_bytes == 3
    retry = store.write_immutable(ids, PurePosixPath("derived/chunks.jsonl"), ChunkOnly(b"{}\n"))
    assert retry == record
    with pytest.raises(ArtifactStoreError, match="immutable"):
        store.write_immutable(ids, PurePosixPath("derived/chunks.jsonl"), ChunkOnly(b"different"))
    manifest = store.write_manifest(ids, (record,))
    assert manifest.relative_path == PurePosixPath("manifests/artifacts.json")
    store.delete_version_tree(ids)
    assert not store.version_root(ids).exists()
    assert (tmp_path / "knowledge" / "artifacts").is_dir()
