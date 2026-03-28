from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class AlertResult:
    level: str
    message: str


def evaluate_error_rate(*, error_count: int, total_count: int, threshold: float = 0.05) -> AlertResult | None:
    if total_count <= 0:
        return None
    ratio = error_count / total_count
    if ratio >= threshold:
        return AlertResult(level="warning", message=f"错误率过高: {ratio:.2%}")
    return None


def evaluate_retry_conflict(*, conflict_count: int, threshold: int = 10) -> AlertResult | None:
    if conflict_count >= threshold:
        return AlertResult(level="warning", message=f"重试冲突次数过高: {conflict_count}")
    return None
