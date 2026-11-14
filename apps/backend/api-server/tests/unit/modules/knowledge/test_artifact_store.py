from __future__ import annotations

import base64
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


def test_delete_reserved_embedding_batches_preserves_other_partition(tmp_path):
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    operation = uuid4()
    root = store.root / "staging" / str(operation) / "embedding-batches"
    root.mkdir(parents=True)
    for name in ("a.json", "b.json", f".a.{uuid4().hex}.partial", ".a.unknown.partial"):
        (root / name).write_bytes(b"untrusted bytes")
    store.delete_reserved_embedding_batches(operation, ("a",))
    assert {p.name for p in root.iterdir()} == {"b.json", ".a.unknown.partial"}
    store.delete_reserved_embedding_batches(operation, ("a",))


def test_document_cleanup_can_preserve_shared_job_embedding_batches(tmp_path):
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    operation = uuid4()
    job = store.root / "staging" / str(operation)
    cache = job / "embedding-batches"
    cache.mkdir(parents=True)
    (cache / "target.json").write_bytes(b"target cache")
    (cache / "survivor.json").write_bytes(b"survivor cache")
    (job / "source.pdf").write_bytes(b"managed staging")
    store.delete_reserved_embedding_batches(operation, ("target",))
    store.discard_job_staging(operation, preserve_embedding_batches=True)
    store.require_job_staging_absent(operation, preserve_embedding_batches=True)
    assert {file.name for file in cache.iterdir()} == {"survivor.json"}


def test_reserved_embedding_delete_rejects_invalid_names_and_non_regular_target(tmp_path):
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    operation = uuid4()
    for name in ("../escape", "a.json", "", "x" * 81):
        with pytest.raises(ArtifactStoreError):
            store.delete_reserved_embedding_batches(operation, (name,))
    root = store.root / "staging" / str(operation) / "embedding-batches"
    (root / "a.json").mkdir(parents=True)
    with pytest.raises(ArtifactStoreError):
        store.delete_reserved_embedding_batches(operation, ("a",))


def test_owned_tree_delete_tolerates_concurrent_missing_only_after_exact_absence(
    tmp_path, monkeypatch
):
    import shutil

    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = _ids()
    store.write_immutable(ids, PurePosixPath("source/original.bin"), io.BytesIO(b"owned"))
    outside = tmp_path / "keep.bin"
    outside.write_bytes(b"outside")
    real_rmtree = shutil.rmtree

    def disappeared(path, **kwargs):
        real_rmtree(path, **kwargs)
        raise FileNotFoundError("another exact owner already removed this root")

    monkeypatch.setattr(shutil, "rmtree", disappeared)
    store.delete_version_tree(ids)
    assert not store.version_root(ids).exists() and outside.read_bytes() == b"outside"


def test_owned_tree_delete_does_not_accept_missing_error_while_root_remains(tmp_path, monkeypatch):
    import shutil

    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = _ids()
    store.write_immutable(ids, PurePosixPath("source/original.bin"), io.BytesIO(b"owned"))

    def missing_child(_path, **_kwargs):
        raise FileNotFoundError("missing child does not prove root absence")

    monkeypatch.setattr(shutil, "rmtree", missing_child)
    with pytest.raises(ArtifactStoreError, match="incomplete"):
        store.delete_version_tree(ids)
    assert store.version_root(ids).exists()


def test_owned_tree_delete_preserves_other_io_errors(tmp_path, monkeypatch):
    import shutil

    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = _ids()
    store.write_immutable(ids, PurePosixPath("source/original.bin"), io.BytesIO(b"owned"))

    def denied(_path, **_kwargs):
        raise PermissionError("unrelated locked filesystem error")

    monkeypatch.setattr(shutil, "rmtree", denied)
    with pytest.raises(PermissionError):
        store.delete_version_tree(ids)
    assert store.version_root(ids).exists()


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


def test_visual_read_requires_manifest_hash_mime_and_byte_budget(tmp_path) -> None:
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = _ids()
    pixel = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4z8DwHwAFgAI/ScL/nwAAAABJRU5ErkJggg=="
    )
    image = store.write_immutable(ids, PurePosixPath("mineru/visual.png"), ChunkOnly(pixel))
    initial = store.write_manifest(ids, (image,))
    from src.modules.knowledge.artifacts.manifest import write_publication_manifest

    manifest = write_publication_manifest(store, ids, initial.sha256, ())
    verified = store.read_visual_asset(
        ids,
        str(image.relative_path),
        expected_manifest_sha256=manifest.sha256,
        expected_asset_sha256=image.sha256,
        max_bytes=1024,
    )
    assert verified.media_type == "image/png"
    assert verified.data == pixel
    for kwargs in (
        {"expected_manifest_sha256": "a" * 64},
        {"expected_asset_sha256": "b" * 64},
        {"max_bytes": 1},
    ):
        parameters = {
            "expected_manifest_sha256": manifest.sha256,
            "expected_asset_sha256": image.sha256,
            "max_bytes": 1024,
            **kwargs,
        }
        with pytest.raises(ArtifactStoreError):
            store.read_visual_asset(
                ids,
                str(image.relative_path),
                **parameters,
            )


def test_visual_read_rejects_traversal_and_missing_manifest_entry(tmp_path) -> None:
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = _ids()
    image = store.write_immutable(
        ids, PurePosixPath("mineru/visual.png"), ChunkOnly(b"synthetic-png")
    )
    initial = store.write_manifest(ids, ())
    from src.modules.knowledge.artifacts.manifest import write_publication_manifest

    manifest = write_publication_manifest(store, ids, initial.sha256, ())
    for path in ("../visual.png", str(image.relative_path)):
        with pytest.raises(ArtifactStoreError):
            store.read_visual_asset(
                ids,
                path,
                expected_manifest_sha256=manifest.sha256,
                expected_asset_sha256=image.sha256,
                max_bytes=1024,
            )


def test_visual_read_rejects_mime_spoof_and_symlink(tmp_path) -> None:
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = _ids()
    image = store.write_immutable(
        ids, PurePosixPath("mineru/spoof.png"), ChunkOnly(b"not-an-image")
    )
    initial = store.write_manifest(ids, (image,))
    from src.modules.knowledge.artifacts.manifest import write_publication_manifest

    manifest = write_publication_manifest(store, ids, initial.sha256, ())
    with pytest.raises(ArtifactStoreError, match="integrity"):
        store.read_visual_asset(
            ids,
            str(image.relative_path),
            expected_manifest_sha256=manifest.sha256,
            expected_asset_sha256=image.sha256,
            max_bytes=1024,
        )

    external = tmp_path / "external.png"
    external.write_bytes(b"\x89PNG\r\n\x1a\nprivate")
    link = store.version_root(ids) / "mineru" / "linked.png"
    try:
        link.symlink_to(external)
    except OSError:
        return
    with pytest.raises(ArtifactStoreError):
        store.read_visual_asset(
            ids,
            "mineru/linked.png",
            expected_manifest_sha256=manifest.sha256,
            expected_asset_sha256=image.sha256,
            max_bytes=1024,
        )


@pytest.mark.parametrize(
    "ancestor", ["artifacts", "base", "document", "canonical", "staging", "job"]
)
def test_linked_owned_ancestors_are_rejected_before_read_or_delete(tmp_path, ancestor) -> None:
    import subprocess

    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids, job = _ids(), uuid4()
    external = tmp_path / "external"
    external.mkdir()
    sentinel = external / "sentinel"
    sentinel.write_bytes(b"untouched")
    root = store.root
    paths = {
        "artifacts": root / "artifacts",
        "base": root / "artifacts" / str(ids.knowledge_base_id),
        "document": root / "artifacts" / str(ids.knowledge_base_id) / str(ids.document_id),
        "canonical": store.version_root(ids),
        "staging": root / "staging",
        "job": root / "staging" / str(job),
    }
    link = paths[ancestor]
    link.parent.mkdir(parents=True, exist_ok=True)
    if link.exists():
        link.rmdir()
    if os.name == "nt":
        subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(external)], check=True, capture_output=True
        )
    else:
        link.symlink_to(external, target_is_directory=True)
    if ancestor in {"staging", "job"}:
        if ancestor == "staging":
            (external / str(job)).mkdir()
        with pytest.raises(ArtifactStoreError):
            store.discard_job_staging(job)
    else:
        suffix = paths["canonical"].relative_to(link)
        target = external / suffix / "derived" / "body"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"body")
        import hashlib

        from src.modules.knowledge.artifacts.store import ArtifactReference

        reference = ArtifactReference(
            ids, PurePosixPath("derived/body"), 4, hashlib.sha256(b"body").hexdigest()
        )
        with pytest.raises(ArtifactStoreError):
            store.open_verified(reference)
        with pytest.raises(ArtifactStoreError):
            store.read_manifest(
                ids,
                PurePosixPath("manifests/canonical.json"),
                hashlib.sha256(b"body").hexdigest(),
                max_bytes=10,
            )
        with pytest.raises(ArtifactStoreError):
            store.delete_version_tree(ids)
    assert sentinel.read_bytes() == b"untouched"


@pytest.mark.parametrize("anchor", ["knowledge", "corpus"])
def test_linked_corpus_anchor_is_rejected(tmp_path, anchor) -> None:
    import subprocess

    external = tmp_path / "outside"
    external.mkdir()
    sentinel = external / "sentinel"
    sentinel.write_bytes(b"untouched")
    link = tmp_path / ("knowledge" if anchor == "knowledge" else "corpus")
    if os.name == "nt":
        subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(external)], check=True, capture_output=True
        )
    else:
        link.symlink_to(external, target_is_directory=True)
    root = link if anchor == "knowledge" else link / "knowledge"
    with pytest.raises(ArtifactStoreError):
        ArtifactStore(root, max_source_bytes=1024)
    assert sentinel.read_bytes() == b"untouched"


def test_bounded_digest_reference_checks_hash_and_size(tmp_path) -> None:
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = _ids()
    record = store.write_immutable(
        ids, PurePosixPath("manifests/canonical.json"), io.BytesIO(b"manifest")
    )
    data, reference = store.read_manifest(
        ids, PurePosixPath("manifests/canonical.json"), record.sha256, max_bytes=20
    )
    assert data == b"manifest"
    with store.open_verified(reference) as source:
        assert source.read() == b"manifest"
    with pytest.raises(ArtifactStoreError):
        store.read_manifest(ids, PurePosixPath("manifests/canonical.json"), "0" * 64, max_bytes=20)
    with pytest.raises(ArtifactStoreError):
        store.read_manifest(
            ids, PurePosixPath("manifests/canonical.json"), record.sha256, max_bytes=1
        )


def test_canonical_manifest_rechecks_returned_bytes(tmp_path, monkeypatch) -> None:
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = _ids()
    record = store.write_immutable(
        ids, PurePosixPath("manifests/canonical.json"), io.BytesIO(b"original")
    )
    monkeypatch.setattr(store, "open_verified", lambda _reference: io.BytesIO(b"modified"))
    with pytest.raises(ArtifactStoreError):
        store.read_manifest(
            ids, PurePosixPath("manifests/canonical.json"), record.sha256, max_bytes=100
        )
