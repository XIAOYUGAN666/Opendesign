from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator
from typing import Any

from app.platform.config import AppSettings


@contextlib.asynccontextmanager
async def open_sqlite_checkpointer(settings: AppSettings) -> AsyncIterator[Any]:
    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

    checkpoint_path = settings.checkpoint_db_path
    await asyncio.to_thread(checkpoint_path.parent.mkdir, parents=True, exist_ok=True)
    async with AsyncSqliteSaver.from_conn_string(str(checkpoint_path)) as checkpointer:
        await checkpointer.setup()
        yield checkpointer


@contextlib.asynccontextmanager
async def open_sqlite_store(settings: AppSettings) -> AsyncIterator[Any]:
    from langgraph.store.sqlite.aio import AsyncSqliteStore

    store_path = settings.memory_store_db_path
    await asyncio.to_thread(store_path.parent.mkdir, parents=True, exist_ok=True)
    async with AsyncSqliteStore.from_conn_string(str(store_path)) as store:
        await store.setup()
        yield store
