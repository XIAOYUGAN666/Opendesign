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
        self._samples: DefaultDict[str, list[float]] = defaultdict(list)

    def incr(self, name: str, value: int = 1) -> None:
        self._counters[name].value += value

    def get(self, name: str) -> int:
        return self._counters[name].value

    def add(self, name: str, value: int) -> None:
        self._counters[name].value += value

    def record_first_event_latency_ms(self, latency_ms: float) -> None:
        self._samples["first_event_latency_ms"].append(float(latency_ms))

    def record_retry_result(self, *, success: bool) -> None:
        self.incr("retry_attempt_total")
        if success:
            self.incr("retry_success_total")

    def record_recovery_duration_ms(self, duration_ms: float) -> None:
        self._samples["recovery_duration_ms"].append(float(duration_ms))

    def retry_success_rate(self) -> float:
        attempts = self.get("retry_attempt_total")
        if attempts <= 0:
            return 0.0
        return self.get("retry_success_total") / float(attempts)

    def sample_average(self, name: str) -> float:
        values = self._samples.get(name, [])
        if not values:
            return 0.0
        return float(sum(values) / len(values))

    def snapshot(self) -> dict[str, int | float]:
        snapshot: dict[str, int | float] = {k: v.value for k, v in self._counters.items()}
        snapshot["retry_success_rate"] = self.retry_success_rate()
        snapshot["first_event_latency_ms_avg"] = self.sample_average("first_event_latency_ms")
        snapshot["recovery_duration_ms_avg"] = self.sample_average("recovery_duration_ms")
        return snapshot

    def reset_for_tests(self) -> None:
        self._counters.clear()
        self._samples.clear()


METRICS = MetricsRegistry()
