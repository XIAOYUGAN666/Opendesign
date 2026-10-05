from __future__ import annotations

import io
import os
import zipfile
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError

from src.modules.knowledge.artifacts.store import ArtifactStore, ArtifactStoreError
from src.modules.knowledge.enums import KnowledgeErrorCategory
from src.modules.knowledge.ingestion.sources.local_file import LocalFileSource, LocalFileSourceError
from src.modules.knowledge.provider_policy import MINERU_POLICY
from src.modules.knowledge.schemas import LocalFileIngestionRequest


def _zip_bytes(marker: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as target:
        target.writestr("[Content_Types].xml", "<Types/>")
        target.writestr(f"{marker}/document.xml", "<root/>")
    return buffer.getvalue()


VALID_BYTES = {
    ".pdf": b"%PDF-1.7\n",
    ".png": b"\x89PNG\r\n\x1a\nrest",
    ".jpg": b"\xff\xd8\xffrest",
    ".jpeg": b"\xff\xd8\xffrest",
    ".jp2": b"\x00\x00\x00\x0cjP  \r\n\x87\n",
    ".webp": b"RIFF\x04\x00\x00\x00WEBP",
    ".gif": b"GIF89arest",
    ".bmp": b"BMrest",
    ".doc": b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1rest",
    ".ppt": b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1rest",
    ".xls": b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1rest",
    ".docx": _zip_bytes("word"),
    ".pptx": _zip_bytes("ppt"),
    ".xlsx": _zip_bytes("xl"),
    ".html": b"<!doctype html><html><body>safe</body></html>",
    ".htm": b"<html><body>safe</body></html>",
}


def test_every_qualified_extension_requires_matching_content(tmp_path: Path) -> None:
    assert set(VALID_BYTES) == set(MINERU_POLICY.accepted_extensions)
    source = LocalFileSource(ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024 * 1024))
    for suffix, data in VALID_BYTES.items():
        path = tmp_path / f"fixture{suffix}"
        path.write_bytes(data)
        staged = source.stage(uuid4(), str(path))
        assert staged.display_name == path.name
        assert staged.source_identity_sha256


def test_suffix_signature_mismatch_is_safe_and_does_not_echo_path(tmp_path: Path) -> None:
    selected = tmp_path / "private-parent" / "bad.pdf"
    selected.parent.mkdir()
    selected.write_bytes(b"not a pdf")
    source = LocalFileSource(ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024))
    with pytest.raises(LocalFileSourceError) as raised:
        source.stage(uuid4(), str(selected))
    assert raised.value.category is KnowledgeErrorCategory.UNSUPPORTED_FILE_TYPE
    assert str(selected) not in repr(raised.value)


def test_empty_symlink_and_request_ordinals_fail_closed(tmp_path: Path) -> None:
    source = LocalFileSource(ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024))
    empty = tmp_path / "empty.pdf"
    empty.touch()
    with pytest.raises(LocalFileSourceError) as empty_error:
        source.stage(uuid4(), str(empty))
    assert empty_error.value.category is KnowledgeErrorCategory.FILE_EMPTY

    target = tmp_path / "target.pdf"
    target.write_bytes(VALID_BYTES[".pdf"])
    link = tmp_path / "link.pdf"
    try:
        link.symlink_to(target)
    except OSError:
        pass
    else:
        with pytest.raises(LocalFileSourceError) as link_error:
            source.stage(uuid4(), str(link))
        assert link_error.value.category is KnowledgeErrorCategory.FILE_UNREADABLE

    with pytest.raises(ValidationError):
        LocalFileIngestionRequest.model_validate(
            {
                "idempotencyKey": str(uuid4()),
                "files": [
                    {"ordinal": 0, "selectedPath": "private-a"},
                    {"ordinal": 0, "selectedPath": "private-b"},
                ],
            }
        )
    with pytest.raises(ValidationError):
        LocalFileIngestionRequest.model_validate(
            {
                "idempotencyKey": str(uuid4()),
                "files": [
                    {"ordinal": ordinal, "selectedPath": f"private-{ordinal}"}
                    for ordinal in range(20)
                ]
                + [{"ordinal": 19, "selectedPath": "private-overflow"}],
            }
        )
    with pytest.raises(ValidationError):
        LocalFileIngestionRequest.model_validate(
            {
                "idempotencyKey": str(uuid4()),
                "files": [
                    {"ordinal": 1, "selectedPath": "private-b"},
                    {"ordinal": 0, "selectedPath": "private-a"},
                ],
            }
        )
    request = LocalFileIngestionRequest.model_validate(
        {"idempotencyKey": str(uuid4()), "files": [{"ordinal": 0, "selectedPath": "private"}]}
    )
    assert "private" not in repr(request)


@pytest.mark.parametrize(
    ("store", "expected"),
    [
        (lambda root: ArtifactStore(root, max_source_bytes=4), "source_exceeds_local_limit"),
        (
            lambda root: ArtifactStore(root, max_source_bytes=1024, free_bytes=lambda _: 0),
            "insufficient_storage",
        ),
    ],
)
def test_storage_limits_map_to_safe_categories(
    tmp_path: Path,
    store: Callable[[Path], ArtifactStore],
    expected: str,
) -> None:
    selected = tmp_path / "private-budget.pdf"
    selected.write_bytes(VALID_BYTES[".pdf"])
    source = LocalFileSource(store(tmp_path / "knowledge"))
    with pytest.raises(LocalFileSourceError) as raised:
        source.stage(uuid4(), str(selected))
    assert raised.value.category.value == expected
    assert str(selected) not in repr(raised.value)


def test_source_copy_errors_and_identity_normalization_are_safe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    selected = tmp_path / "PRIVATE.pdf"
    selected.write_bytes(VALID_BYTES[".pdf"])
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    source = LocalFileSource(store)

    def changed_during_copy(*_args: object) -> None:
        raise ArtifactStoreError("source changed during copy")

    monkeypatch.setattr(store, "stage_source", changed_during_copy)
    with pytest.raises(LocalFileSourceError) as raised:
        source.stage(uuid4(), str(selected))
    assert raised.value.category is KnowledgeErrorCategory.FILE_CHANGED_DURING_COPY
    assert str(selected) not in repr(raised.value)
    assert str(selected) not in caplog.text

    monkeypatch.undo()
    upper = source.stage(uuid4(), str(selected))
    lower_path = tmp_path / "private.pdf"
    lower_path.write_bytes(VALID_BYTES[".pdf"])
    lower = source.stage(uuid4(), str(lower_path))
    assert upper.source_identity_sha256 == lower.source_identity_sha256


def test_stale_staging_recovery_quarantines_only_unowned_uuid_roots(tmp_path: Path) -> None:
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    owned = uuid4()
    unowned = uuid4()
    recent = uuid4()
    for job_id in (owned, unowned, recent):
        (store.root / "staging" / str(job_id)).mkdir()
    invalid = store.root / "staging" / "not-a-job"
    invalid.mkdir()
    old = (datetime.now(UTC) - timedelta(days=2)).timestamp()
    os.utime(store.root / "staging" / str(owned), (old, old))
    os.utime(store.root / "staging" / str(unowned), (old, old))

    candidates = store.stale_staging_job_ids(datetime.now(UTC) - timedelta(days=1))
    assert candidates == frozenset({owned, unowned})
    assert store.quarantine_unowned_staging(candidates, frozenset({owned})) == 1
    assert (store.root / "staging" / str(owned)).is_dir()
    assert (store.root / "staging" / str(recent)).is_dir()
    assert invalid.is_dir()
    assert not (store.root / "staging" / str(unowned)).exists()
    assert len(list((store.root / "quarantine").glob(f"staging-{unowned}-*"))) == 1
