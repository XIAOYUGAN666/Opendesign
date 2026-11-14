from __future__ import annotations

import asyncio
import inspect
from collections import deque
from pathlib import Path

from src.modules.knowledge.composition import MinerUPort
from src.modules.knowledge.integrations.mineru import (
    MinerUArtifactSet,
    MinerUProviderError,
    MinerUStatus,
    MinerUSubmission,
    SourceSegmentInput,
)
from src.modules.knowledge.provider_policy import MINERU_POLICY


class ConcurrencyLimitedMinerU:
    def __init__(self, delegate: MinerUPort, limit: int) -> None:
        if limit < 1:
            raise ValueError("MinerU concurrency must be positive")
        self.delegate = delegate
        self.limit = limit
        self._semaphore = asyncio.Semaphore(limit)
        self._submissions: deque[
            tuple[tuple[SourceSegmentInput, ...], asyncio.Future[tuple[MinerUSubmission, ...]]]
        ] = deque()
        self._submit_task: asyncio.Task[None] | None = None

    async def submit_file(self, segment: SourceSegmentInput) -> MinerUSubmission:
        return (await self.submit_files((segment,)))[0]

    async def submit_files(
        self, segments: tuple[SourceSegmentInput, ...]
    ) -> tuple[MinerUSubmission, ...]:
        if not 1 <= len(segments) <= MINERU_POLICY.max_batch_files:
            raise ValueError("invalid MinerU submission group")
        future: asyncio.Future[tuple[MinerUSubmission, ...]] = (
            asyncio.get_running_loop().create_future()
        )
        self._submissions.append((segments, future))
        if self._submit_task is None:
            self._submit_task = asyncio.create_task(self._flush_submissions())
        return await future

    async def _flush_submissions(self) -> None:
        # Coalesce already-admitted jobs briefly; never wait for a batch to fill.
        await asyncio.sleep(0.03)
        try:
            while self._submissions:
                initial, future = self._submissions.popleft()
                if future.cancelled():
                    continue
                requests = [(initial, future)]
                group = list(initial)
                data_ids = {item.data_id for item in group}
                paths = {item.path for item in group}
                while self._submissions:
                    items, next_future = self._submissions[0]
                    if next_future.cancelled():
                        self._submissions.popleft()
                        continue
                    if (
                        items[0].model != group[0].model
                        or len(group) + len(items) > MINERU_POLICY.max_batch_files
                        or any(item.data_id in data_ids or item.path in paths for item in items)
                    ):
                        break
                    requests.append(self._submissions.popleft())
                    group.extend(items)
                    data_ids.update(item.data_id for item in items)
                    paths.update(item.path for item in items)
                try:
                    async with self._semaphore:
                        accepted = await self.delegate.submit_files(tuple(group))
                    if tuple(item.data_id for item in accepted) != tuple(
                        item.data_id for item in group
                    ):
                        raise ValueError("MinerU batch returned unrelated submissions")
                except Exception as error:  # noqa: BLE001 -- propagate the provider boundary outcome.
                    for _, waiter in requests:
                        if not waiter.done():
                            waiter.set_exception(error)
                    continue
                offset = 0
                for items, waiter in requests:
                    if not waiter.done():
                        waiter.set_result(accepted[offset : offset + len(items)])
                    offset += len(items)
        finally:
            self._submit_task = None

    async def poll(self, submission: MinerUSubmission) -> MinerUStatus:
        async with self._semaphore:
            return await self.delegate.poll(submission)

    async def poll_batch(
        self, submissions: tuple[MinerUSubmission, ...]
    ) -> dict[str, MinerUStatus | MinerUProviderError]:
        async with self._semaphore:
            return await self.delegate.poll_batch(submissions)

    async def save_all(
        self, submission: MinerUSubmission, destination: Path, *, status: MinerUStatus | None = None
    ) -> MinerUArtifactSet:
        async with self._semaphore:
            return await self.delegate.save_all(submission, destination, status=status)

    async def close(self) -> None:
        if self._submit_task is not None:
            await self._submit_task
        close = getattr(self.delegate, "close", None)
        if close is None:
            return
        result = close()
        if inspect.isawaitable(result):
            await result
