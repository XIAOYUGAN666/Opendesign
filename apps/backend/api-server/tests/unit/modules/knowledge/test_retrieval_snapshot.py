from __future__ import annotations

from datetime import UTC, datetime
from typing import Self
from uuid import UUID

import pytest

from src.modules.knowledge.exceptions import KnowledgeSearchFailure
from src.modules.knowledge.retrieval.contracts import SelectedScope
from src.modules.knowledge.retrieval.snapshot import (
    SnapshotDocumentVersion,
    build_snapshot,
    freeze_snapshot,
    revalidate_snapshot,
)

BASE_A = UUID("00000000-0000-0000-0000-000000000001")
BASE_B = UUID("00000000-0000-0000-0000-000000000002")
DOCUMENT = UUID("00000000-0000-0000-0000-000000000003")
VERSION = UUID("00000000-0000-0000-0000-000000000004")


def document(*, manifest_hash: str = "a" * 64) -> SnapshotDocumentVersion:
    return SnapshotDocumentVersion(
        knowledge_base_id=BASE_A,
        knowledge_base_name="Synthetic A",
        document_id=DOCUMENT,
        document_name="Synthetic bridge",
        version_id=VERSION,
        artifact_manifest_sha256=manifest_hash,
        published_at=datetime(2026, 9, 15, tzinfo=UTC),
    )


def test_manifest_digest_is_stable_under_row_order_and_duplicates() -> None:
    left = build_snapshot([BASE_B, BASE_A, BASE_A], [document(), document()])
    right = build_snapshot([BASE_A, BASE_B], [document()])
    assert left.snapshot_id == right.snapshot_id
    assert left.knowledge_base_ids == (BASE_A, BASE_B)
    assert left.version_ids == (VERSION,)
    assert len(left.documents) == 1


def test_publish_manifest_change_changes_exact_snapshot() -> None:
    first = build_snapshot([BASE_A], [document()])
    changed = build_snapshot([BASE_A], [document(manifest_hash="b" * 64)])
    assert first.snapshot_id != changed.snapshot_id
    assert first.documents != changed.documents


def test_empty_scope_is_explicit_and_not_an_unfiltered_search() -> None:
    empty = build_snapshot([], [])
    assert empty.knowledge_base_ids == ()
    assert empty.version_ids == ()
    assert len(empty.snapshot_id) == 64


class _Rows:
    def __init__(self, rows: list[tuple[object, ...]]) -> None:
        self.rows = rows

    def all(self) -> list[tuple[object, ...]]:
        return self.rows


class _Session:
    def __init__(self, rows: list[tuple[object, ...]]) -> None:
        self.rows = rows

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_args: object) -> None:
        return None

    async def execute(self, _statement: object) -> _Rows:
        return _Rows(self.rows)


@pytest.mark.asyncio
async def test_freeze_rejects_inactive_selected_base_and_revalidation_detects_change() -> None:
    scope = SelectedScope(kind="selected", knowledge_base_ids=(BASE_A,))
    with pytest.raises(KnowledgeSearchFailure) as invalid:
        await freeze_snapshot(lambda: _Session([]), scope)
    assert invalid.value.details == {"code": "knowledge_scope_invalid"}

    current = [
        (
            BASE_A,
            "Synthetic A",
            DOCUMENT,
            "Synthetic bridge",
            VERSION,
            "a" * 64,
            datetime(2026, 9, 15, tzinfo=UTC),
            1,
        )
    ]
    frozen = await freeze_snapshot(lambda: _Session(current), scope)
    assert frozen.version_ids == (VERSION,)
    changed = [
        (
            BASE_A,
            "Synthetic A",
            DOCUMENT,
            "Synthetic bridge",
            VERSION,
            "b" * 64,
            datetime(2026, 9, 15, tzinfo=UTC),
            1,
        )
    ]
    assert not await revalidate_snapshot(lambda: _Session(changed), frozen)


@pytest.mark.asyncio
async def test_empty_selected_scope_does_not_open_database_session() -> None:
    scope = SelectedScope(kind="selected", knowledge_base_ids=())

    def unavailable() -> _Session:
        raise AssertionError("database session must not open")

    frozen = await freeze_snapshot(unavailable, scope)
    assert frozen.knowledge_base_ids == ()
