from __future__ import annotations

import os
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
from tests.compatibility.knowledge.fixtures import format_rows, make_format

_PDF_HEADER = b"%PDF-1.7\n"


def test_every_qualified_extension_requires_matching_content(tmp_path: Path) -> None:
    assert {row["extension"] for row in format_rows()} == MINERU_POLICY.accepted_extensions
    source = LocalFileSource(ArtifactStore(tmp_path / "knowledge", max_source_bytes=16 * 1024**2))
    for row in format_rows():
        path = make_format(row, tmp_path)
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
    target.write_bytes(_PDF_HEADER)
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
    selected.write_bytes(_PDF_HEADER)
    source = LocalFileSource(store(tmp_path / "knowledge"))
    with pytest.raises(LocalFileSourceError) as raised:
        source.stage(uuid4(), str(selected))
    assert raised.value.category.value == expected
    assert str(selected) not in repr(raised.value)


def test_source_copy_errors_and_identity_normalization_are_safe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    selected = tmp_path / "PRIVATE.pdf"
    selected.write_bytes(_PDF_HEADER)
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
    lower_path.write_bytes(_PDF_HEADER)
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
