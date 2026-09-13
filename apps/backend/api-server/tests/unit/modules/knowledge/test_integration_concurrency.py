from __future__ import annotations

import asyncio

import pytest

from src.modules.knowledge.integrations.concurrency import ConcurrencyLimitedTextEmbeddings


class _MeasuredTextEmbeddings:
    def __init__(self) -> None:
        self.active = 0
        self.maximum = 0

    async def embed_documents(self, inputs):
        self.active += 1
        self.maximum = max(self.maximum, self.active)
        await asyncio.sleep(0.01)
        self.active -= 1
        return ()


@pytest.mark.asyncio
async def test_text_provider_limit_is_shared_across_concurrent_jobs() -> None:
    delegate = _MeasuredTextEmbeddings()
    limited = ConcurrencyLimitedTextEmbeddings(delegate, 2)

    await asyncio.gather(*(limited.embed_documents(()) for _ in range(6)))

    assert delegate.maximum == 2
