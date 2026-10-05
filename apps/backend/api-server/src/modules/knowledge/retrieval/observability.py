"""Low-cardinality retrieval telemetry; no query, IDs, evidence or image data."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Literal

Stage = Literal["request", "snapshot", "embedding", "qdrant", "hydration", "revalidation"]
StageStatus = Literal["ok", "error"]


@dataclass(frozen=True, slots=True)
class RetrievalStageEvent:
    stage: Stage
    status: StageStatus
    elapsed_ms: int
    count: int


_LOGGER = logging.getLogger(__name__)


def _log_stage(event: RetrievalStageEvent) -> None:
    _LOGGER.info(
        "knowledge_retrieval stage=%s status=%s elapsed_ms=%d count=%d",
        event.stage,
        event.status,
        event.elapsed_ms,
        event.count,
    )


class RetrievalObserver:
    """Only the application-owned sink may receive structurally safe events."""

    def __init__(self, sink: Callable[[RetrievalStageEvent], None] | None = None) -> None:
        self._sink = sink if sink is not None else _log_stage

    @contextmanager
    def stage(self, name: Stage, *, count: Callable[[], int] | None = None) -> Iterator[None]:
        started = time.monotonic()
        status: StageStatus = "ok"
        try:
            yield
        except BaseException:
            status = "error"
            raise
        finally:
            observed_count = count() if status == "ok" and count is not None else 0
            self._sink(
                RetrievalStageEvent(
                    stage=name,
                    status=status,
                    elapsed_ms=max(0, int((time.monotonic() - started) * 1000)),
                    count=max(0, min(10_000, observed_count)),
                )
            )
