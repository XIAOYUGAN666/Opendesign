from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from dlubal_rfem_mcp_server.history import ToolHistoryStore


def test_track_records_only_safe_metadata(tmp_path: Path) -> None:
    path = tmp_path / "recent.json"
    store = ToolHistoryStore(path, limit=10)

    with store.track(
        "dlubal-rfem-mcp_server",
        "dlubal_rfem_run_rfem_script",
        "execute",
    ):
        pass

    records = json.loads(path.read_text(encoding="utf-8"))
    assert len(records) == 1
    record = records[0]
    assert set(record) == {
        "id",
        "providerId",
        "toolName",
        "status",
        "startedAt",
        "durationMs",
        "risk",
    }
    assert record["status"] == "complete"
    assert record["durationMs"] >= 0


def test_track_redacts_exception_message(tmp_path: Path) -> None:
    path = tmp_path / "recent.json"
    store = ToolHistoryStore(path, limit=10)

    with pytest.raises(RuntimeError, match="api-key-secret"):
        with store.track("provider", "tool", "write"):
            raise RuntimeError("api-key-secret")

    records = store.read()
    assert records[0]["status"] == "error"
    assert records[0]["error"] == "RuntimeError"
    assert "api-key-secret" not in path.read_text(encoding="utf-8")


def test_history_keeps_only_latest_records(tmp_path: Path) -> None:
    store = ToolHistoryStore(tmp_path / "recent.json", limit=3)

    for index in range(5):
        with store.track("provider", f"tool-{index}", "read"):
            pass

    assert [record["toolName"] for record in store.read()] == [
        "tool-4",
        "tool-3",
        "tool-2",
    ]


def test_history_writes_atomically_without_temp_files(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "recent.json"
    store = ToolHistoryStore(path, limit=10)

    with store.track("provider", "tool", "read"):
        pass

    assert path.is_file()
    assert list(path.parent.glob("*.tmp")) == []


def test_history_recovers_from_corrupt_json(tmp_path: Path) -> None:
    path = tmp_path / "recent.json"
    path.write_text("not-json", encoding="utf-8")
    store = ToolHistoryStore(path, limit=10)

    assert store.read() == []
    with store.track("provider", "tool", "read"):
        pass

    assert len(json.loads(path.read_text(encoding="utf-8"))) == 1


def test_history_serializes_concurrent_writers(tmp_path: Path) -> None:
    store = ToolHistoryStore(tmp_path / "recent.json", limit=50)

    def call(index: int) -> None:
        with store.track("provider", f"tool-{index}", "read"):
            pass

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(call, range(30)))

    records = store.read()
    assert len(records) == 30
    assert {record["toolName"] for record in records} == {
        f"tool-{index}" for index in range(30)
    }
