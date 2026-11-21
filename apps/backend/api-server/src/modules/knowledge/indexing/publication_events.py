from __future__ import annotations

from uuid import UUID, uuid5

from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.knowledge.models import KnowledgeCompilationChange, KnowledgeIndexProjection


async def record_compilation_change(
    session: AsyncSession,
    operation_id: UUID,
    *,
    base_id: UUID,
    document_id: UUID,
    previous: UUID | None,
    current: UUID | None,
) -> None:
    if current == previous:
        return
    await session.execute(
        insert(KnowledgeCompilationChange)
        .values(
            id=uuid5(operation_id, f"compilation/{document_id}/{previous}/{current}"),
            knowledge_base_id=base_id,
            document_id=document_id,
            previous_revision_id=previous,
            canonical_revision_id=current,
        )
        .on_conflict_do_nothing()
    )


async def retire_projection(session: AsyncSession, canonical_id: UUID) -> None:
    await session.execute(
        update(KnowledgeIndexProjection)
        .where(
            KnowledgeIndexProjection.canonical_revision_id == canonical_id,
        )
        .values(cleanup_pending=True)
    )
