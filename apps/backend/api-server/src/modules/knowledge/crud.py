"""Persistence helpers for the knowledge aggregate are introduced with catalog behavior."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.models import (
    CanonicalRevision,
    GenerationCanonicalRevision,
    IndexGeneration,
    KnowledgeDocument,
    KnowledgeGenerationCatalog,
)


@asynccontextmanager
async def operation_claim(
    session_factory: async_sessionmaker[AsyncSession], operation_id: UUID, *, wait: bool = False
) -> AsyncIterator[bool]:
    """Reuse the job/revision publisher's physical-session advisory claim namespace."""
    key = int.from_bytes(operation_id.bytes[:8], "big", signed=True)
    async with session_factory() as session:
        acquired = False
        try:
            if wait:
                await session.scalar(select(func.pg_advisory_lock(key)))
                acquired = True
            else:
                acquired = bool(await session.scalar(select(func.pg_try_advisory_lock(key))))
            yield acquired
        finally:
            if acquired:
                await session.scalar(select(func.pg_advisory_unlock(key)))


async def current_canonical(session: AsyncSession, document_id: UUID) -> CanonicalRevision | None:
    """The catalog mapping is the only published document pointer."""
    result: CanonicalRevision | None = await session.scalar(
        select(CanonicalRevision)
        .join(
            GenerationCanonicalRevision,
            GenerationCanonicalRevision.canonical_revision_id == CanonicalRevision.id,
        )
        .join(
            KnowledgeGenerationCatalog,
            KnowledgeGenerationCatalog.current_generation_id
            == GenerationCanonicalRevision.generation_id,
        )
        .join(KnowledgeDocument, KnowledgeDocument.id == CanonicalRevision.document_id)
        .where(
            KnowledgeGenerationCatalog.id == 1,
            CanonicalRevision.document_id == document_id,
            KnowledgeDocument.state.not_in(("deleting", "delete_failed", "deleted")),
        )
    )
    return result


async def canonical_publication_state(
    session: AsyncSession, canonical: CanonicalRevision
) -> Literal["pending", "published", "superseded"]:
    current = await current_canonical(session, canonical.document_id)
    if current is not None and current.id == canonical.id:
        return "published"
    retained = await session.scalar(
        select(IndexGeneration.id)
        .join(
            GenerationCanonicalRevision,
            GenerationCanonicalRevision.generation_id == IndexGeneration.id,
        )
        .where(
            GenerationCanonicalRevision.canonical_revision_id == canonical.id,
            IndexGeneration.state.in_(("published", "superseded")),
        )
        .limit(1)
    )
    return "superseded" if retained else "pending"


@dataclass(frozen=True, slots=True)
class KnowledgeCrud:
    """Typed transaction-scoped composition point; Task 5 adds catalog operations."""

    session: AsyncSession
