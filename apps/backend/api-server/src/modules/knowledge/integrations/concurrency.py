from __future__ import annotations

import asyncio
import inspect
from pathlib import Path

from src.modules.knowledge.composition import MinerUPort
from src.modules.knowledge.ingestion.sources.url import PublicWebPageSource
from src.modules.knowledge.integrations.mineru import (
    MinerUArtifactSet,
    MinerUStatus,
    MinerUSubmission,
    SourceSegmentInput,
)


class ConcurrencyLimitedMinerU:
    def __init__(self, delegate: MinerUPort, limit: int) -> None:
        if limit < 1:
            raise ValueError("MinerU concurrency must be positive")
        self.delegate = delegate
        self.limit = limit
        self._semaphore = asyncio.Semaphore(limit)

    async def submit_file(self, segment: SourceSegmentInput) -> MinerUSubmission:
        async with self._semaphore:
            return await self.delegate.submit_file(segment)

    async def submit_webpage(self, source: PublicWebPageSource) -> MinerUSubmission:
        async with self._semaphore:
            return await self.delegate.submit_webpage(source)

    async def poll(self, submission: MinerUSubmission) -> MinerUStatus:
        async with self._semaphore:
            return await self.delegate.poll(submission)

    async def save_all(self, submission: MinerUSubmission, destination: Path) -> MinerUArtifactSet:
        async with self._semaphore:
            return await self.delegate.save_all(submission, destination)

    async def close(self) -> None:
        close = getattr(self.delegate, "close", None)
        if close is None:
            return
        result = close()
        if inspect.isawaitable(result):
            await result
