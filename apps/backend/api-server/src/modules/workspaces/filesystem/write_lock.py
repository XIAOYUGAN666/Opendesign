from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from hashlib import sha256
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


@asynccontextmanager
async def workspace_file_operation_lock(
    session: AsyncSession,
    workspace_id: UUID,
) -> AsyncIterator[None]:
    """Serialize one short Workspace filesystem operation within its transaction."""
    lock_key = int.from_bytes(
        sha256(b"opendesign-workspace-file-operation:" + workspace_id.bytes).digest()[:8],
        byteorder="big",
        signed=True,
    )
    await session.execute(
        text("SELECT pg_advisory_xact_lock(:lock_key)"),
        {"lock_key": lock_key},
    )
    yield
