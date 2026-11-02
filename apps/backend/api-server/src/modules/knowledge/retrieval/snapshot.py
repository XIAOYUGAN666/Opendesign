from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.enums import DocumentState, KnowledgeBaseState, VersionPublishState
from src.modules.knowledge.exceptions import KnowledgeSearchFailure
from src.modules.knowledge.models import KnowledgeBase, KnowledgeDocument, KnowledgeDocumentVersion
from src.modules.knowledge.retrieval.contracts import (
    AllActiveGlobalScope,
    KnowledgeSearchScope,
    SelectedScope,
)
from src.modules.knowledge.retrieval.profile import KnowledgeRetrievalProfileV1


class SnapshotDocumentVersion(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    knowledge_base_id: UUID
    knowledge_base_name: str
    document_id: UUID
    document_name: str
    document_revision: int = Field(default=1, gt=0)
    version_id: UUID
    artifact_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    published_at: datetime


class KnowledgeSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    snapshot_id: str = Field(pattern=r"^[0-9a-f]{64}$")
    knowledge_base_ids: tuple[UUID, ...]
    documents: tuple[SnapshotDocumentVersion, ...]
    scope_kind: Literal["all_active_global", "selected"] = "all_active_global"
    selected_scope_ids: tuple[UUID, ...] = ()

    @property
    def version_ids(self) -> tuple[UUID, ...]:
        return tuple(item.version_id for item in self.documents)


def build_snapshot(
    knowledge_base_ids: list[UUID] | tuple[UUID, ...],
    documents: list[SnapshotDocumentVersion] | tuple[SnapshotDocumentVersion, ...],
    *,
    scope_kind: Literal["all_active_global", "selected"] = "all_active_global",
    selected_scope_ids: tuple[UUID, ...] = (),
) -> KnowledgeSnapshot:
    """Canonicalize one DB statement's manifest and derive an opaque digest."""

    bases = tuple(sorted(set(knowledge_base_ids), key=lambda item: item.hex))
    by_version: dict[UUID, SnapshotDocumentVersion] = {}
    for document in documents:
        if document.knowledge_base_id not in bases:
            raise ValueError("document version is outside the frozen base scope")
        previous = by_version.setdefault(document.version_id, document)
        if previous != document:
            raise ValueError("conflicting current-version manifest rows")
    ordered = tuple(by_version[key] for key in sorted(by_version, key=lambda item: item.hex))
    manifest = {
        "schemaVersion": "knowledge-snapshot-v1",
        "profileVersion": KnowledgeRetrievalProfileV1().version,
        "scopeKind": scope_kind,
        "selectedScopeIds": [str(item) for item in selected_scope_ids],
        "knowledgeBaseIds": [str(item) for item in bases],
        "documents": [item.model_dump(mode="json", exclude_none=True) for item in ordered],
    }
    canonical = json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return KnowledgeSnapshot(
        snapshot_id=hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        knowledge_base_ids=bases,
        documents=ordered,
        scope_kind=scope_kind,
        selected_scope_ids=selected_scope_ids,
    )


async def freeze_snapshot(
    session_factory: async_sessionmaker[AsyncSession] | Callable[[], AsyncSession],
    scope: KnowledgeSearchScope,
) -> KnowledgeSnapshot:
    """Resolve catalog authority from one PostgreSQL MVCC statement."""

    if isinstance(scope, SelectedScope) and not scope.knowledge_base_ids:
        return build_snapshot([], [], scope_kind="selected", selected_scope_ids=())

    statement = (
        select(
            KnowledgeBase.id,
            KnowledgeBase.name,
            KnowledgeDocument.id,
            KnowledgeDocument.display_name,
            KnowledgeDocumentVersion.id,
            KnowledgeDocumentVersion.artifact_manifest_sha256,
            KnowledgeDocumentVersion.published_at,
            KnowledgeDocument.revision,
        )
        .select_from(KnowledgeBase)
        .outerjoin(
            KnowledgeDocument,
            and_(
                KnowledgeDocument.knowledge_base_id == KnowledgeBase.id,
                KnowledgeDocument.state == DocumentState.ACTIVE,
                KnowledgeDocument.enabled.is_(True),
            ),
        )
        .outerjoin(
            KnowledgeDocumentVersion,
            and_(
                KnowledgeDocumentVersion.id == KnowledgeDocument.current_version_id,
                KnowledgeDocumentVersion.publish_state == VersionPublishState.PUBLISHED,
            ),
        )
        .where(KnowledgeBase.state == KnowledgeBaseState.ACTIVE)
    )
    if isinstance(scope, SelectedScope):
        statement = statement.where(KnowledgeBase.id.in_(scope.knowledge_base_ids))

    async with session_factory() as session:
        rows = (await session.execute(statement)).all()

    bases = {row[0] for row in rows}
    if isinstance(scope, SelectedScope) and bases != set(scope.knowledge_base_ids):
        raise KnowledgeSearchFailure("knowledge_scope_invalid")
    documents = [
        SnapshotDocumentVersion(
            knowledge_base_id=base_id,
            knowledge_base_name=base_name,
            document_id=document_id,
            document_name=document_name,
            version_id=version_id,
            artifact_manifest_sha256=manifest_hash,
            published_at=published_at,
            document_revision=document_revision,
        )
        for (
            base_id,
            base_name,
            document_id,
            document_name,
            version_id,
            manifest_hash,
            published_at,
            document_revision,
        ) in rows
        if document_id is not None and version_id is not None and published_at is not None
    ]
    return build_snapshot(
        list(bases),
        documents,
        scope_kind=scope.kind,
        selected_scope_ids=scope.knowledge_base_ids if isinstance(scope, SelectedScope) else (),
    )


async def revalidate_snapshot(
    session_factory: async_sessionmaker[AsyncSession] | Callable[[], AsyncSession],
    snapshot: KnowledgeSnapshot,
) -> bool:
    scope: KnowledgeSearchScope = (
        SelectedScope(kind="selected", knowledge_base_ids=snapshot.selected_scope_ids)
        if snapshot.scope_kind == "selected"
        else AllActiveGlobalScope(kind="all_active_global")
    )
    try:
        current = await freeze_snapshot(session_factory, scope)
    except KnowledgeSearchFailure:
        return False
    return current.snapshot_id == snapshot.snapshot_id
