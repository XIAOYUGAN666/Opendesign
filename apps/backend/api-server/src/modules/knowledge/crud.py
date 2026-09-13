"""Persistence helpers for the knowledge aggregate are introduced with catalog behavior."""

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True, slots=True)
class KnowledgeCrud:
    """Typed transaction-scoped composition point; Task 5 adds catalog operations."""

    session: AsyncSession
