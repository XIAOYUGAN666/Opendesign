from __future__ import annotations


def is_retryable(*, status: str, retry_count: int, max_retries: int) -> tuple[bool, str]:
    if status != "failed":
        return False, "任务当前状态不可重试"
    if retry_count >= max_retries:
        return False, "已达到最大重试次数"
    return True, "ok"
