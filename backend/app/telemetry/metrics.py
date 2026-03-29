from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import DefaultDict


@dataclass(slots=True)
class Counter:
    value: int = 0


class MetricsRegistry:
    def __init__(self) -> None:
        self._counters: DefaultDict[str, Counter] = defaultdict(Counter)

    def incr(self, name: str, value: int = 1) -> None:
        self._counters[name].value += value

    def get(self, name: str) -> int:
        return self._counters[name].value

    def add(self, name: str, value: int) -> None:
        self._counters[name].value += value

    def snapshot(self) -> dict[str, int]:
        return {k: v.value for k, v in self._counters.items()}


METRICS = MetricsRegistry()
