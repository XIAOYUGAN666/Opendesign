from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass(slots=True)
class RetentionPolicy:
    hot_days: int
    delete_days: int

    def classify_tier(self, created_at: datetime) -> str:
        age_days = self._age_days(created_at)
        if age_days < self.hot_days:
            return "hot"
        if age_days < self.delete_days:
            return "archive"
        return "delete"

    def expires_at(self, created_at: datetime) -> datetime:
        return self._to_utc(created_at) + timedelta(days=self.delete_days)

    def _age_days(self, created_at: datetime) -> int:
        now = datetime.now(timezone.utc)
        return (now - self._to_utc(created_at)).days

    @staticmethod
    def _to_utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


def validate_retention_policy(hot_days: int, delete_days: int) -> None:
    if hot_days <= 0:
        raise RuntimeError("SESSION_RETENTION_HOT_DAYS 必须大于 0")
    if delete_days <= hot_days:
        raise RuntimeError("SESSION_RETENTION_DELETE_DAYS 必须大于 SESSION_RETENTION_HOT_DAYS")


def build_retention_policy(*, hot_days: int, delete_days: int) -> RetentionPolicy:
    validate_retention_policy(hot_days, delete_days)
    return RetentionPolicy(hot_days=hot_days, delete_days=delete_days)
