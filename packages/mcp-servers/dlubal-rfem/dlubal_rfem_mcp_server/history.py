from __future__ import annotations

import json
import os
import tempfile
import threading
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterator
from uuid import uuid4


class ToolHistoryStore:
    def __init__(self, path: str | Path, limit: int = 100) -> None:
        if limit < 1:
            raise ValueError("history limit must be at least 1")
        self.path = Path(path)
        self.limit = limit
        self._lock = threading.RLock()

    def read(self) -> list[dict[str, Any]]:
        with self._lock:
            return self._read_unlocked()

    @contextmanager
    def track(
        self,
        provider_id: str,
        tool_name: str,
        risk: str,
    ) -> Iterator[None]:
        record_id = uuid4().hex
        started = time.monotonic()
        record: dict[str, Any] = {
            "id": record_id,
            "providerId": provider_id,
            "toolName": tool_name,
            "status": "running",
            "startedAt": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "durationMs": 0,
            "risk": risk,
        }
        self._prepend(record)

        try:
            yield
        except BaseException as exc:
            self._finish(
                record_id,
                status="error",
                duration_ms=self._elapsed_ms(started),
                error=type(exc).__name__,
            )
            raise
        else:
            self._finish(
                record_id,
                status="complete",
                duration_ms=self._elapsed_ms(started),
            )

    @staticmethod
    def _elapsed_ms(started: float) -> int:
        return max(0, round((time.monotonic() - started) * 1000))

    def _prepend(self, record: dict[str, Any]) -> None:
        with self._lock:
            records = self._read_unlocked()
            records.insert(0, record)
            self._write_unlocked(records[: self.limit])

    def _finish(
        self,
        record_id: str,
        *,
        status: str,
        duration_ms: int,
        error: str | None = None,
    ) -> None:
        with self._lock:
            records = self._read_unlocked()
            for record in records:
                if record.get("id") != record_id:
                    continue
                record["status"] = status
                record["durationMs"] = duration_ms
                if error is not None:
                    record["error"] = error
                break
            self._write_unlocked(records[: self.limit])

    def _read_unlocked(self) -> list[dict[str, Any]]:
        if not self.path.is_file():
            return []
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            return []
        if not isinstance(payload, list):
            return []
        return [record for record in payload if isinstance(record, dict)]

    def _write_unlocked(self, records: list[dict[str, Any]]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                prefix=f".{self.path.name}.",
                suffix=".tmp",
                delete=False,
            ) as handle:
                json.dump(records, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
                temp_path = Path(handle.name)
            os.replace(temp_path, self.path)
        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink()
