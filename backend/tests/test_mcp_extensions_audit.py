from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.mcp_extensions.audit import McpAuditStore, summarize_value
from app.mcp_extensions.secrets import FileSecretStore
from app.mcp_extensions.settings_store import ThreadMcpSettingsStore


def test_file_secret_store_writes_secret_and_returns_redacted_status(tmp_path: Path):
    store = FileSecretStore(tmp_path / "secrets")

    status = store.write_secret("rfem", "api_key", "REAL-SECRET")

    assert status == {
        "connector_id": "rfem",
        "key": "api_key",
        "configured": True,
    }
    assert "REAL-SECRET" in (tmp_path / "secrets" / "rfem.json").read_text(encoding="utf-8")
    assert "REAL-SECRET" not in json.dumps(status)
    assert store.status("rfem", "api_key") == status


def test_file_secret_store_rejects_path_like_connector_ids(tmp_path: Path):
    store = FileSecretStore(tmp_path / "secrets")

    with pytest.raises(ValueError, match="connector_id"):
        store.write_secret("../escape", "api_key", "REAL-SECRET")

    assert not (tmp_path / "escape.json").exists()


def test_thread_mcp_settings_store_round_trips_thread_settings(tmp_path: Path):
    store = ThreadMcpSettingsStore(tmp_path / "mcp-settings.sqlite")

    saved = store.save(
        thread_id="thread-1",
        enabled_connectors=["mock"],
        enabled_tools={"mock": ["mcp__mock__search_catalog"]},
        disabled_tools={"mock": ["mcp__mock__create_design_item"]},
    )
    loaded = store.get("thread-1")

    assert loaded == saved
    assert loaded.thread_id == "thread-1"
    assert loaded.enabled_connectors == ["mock"]
    assert loaded.enabled_tools == {"mock": ["mcp__mock__search_catalog"]}
    assert loaded.disabled_tools == {"mock": ["mcp__mock__create_design_item"]}


def test_summarize_value_redacts_secret_keys_and_limits_length():
    summary = summarize_value(
        {
            "query": "member",
            "api_key": "REAL-SECRET",
            "apiKey": "REAL-SECRET",
            "access_token": "REAL-SECRET",
            "client-secret": "REAL-SECRET",
            "x-api-key": "REAL-SECRET",
            "nested": {"authorization": "Bearer REAL-SECRET"},
            "large": "x" * 5000,
        },
        max_chars=240,
    )

    assert "REAL-SECRET" not in summary
    assert "***" in summary
    assert len(summary) <= 240


def test_summarize_value_respects_tiny_max_chars():
    assert len(summarize_value({"large": "x" * 50}, max_chars=2)) <= 2


def test_mcp_audit_store_records_lifecycle(tmp_path: Path):
    store = McpAuditStore(tmp_path / "audit.sqlite")

    store.record_started(
        thread_id="thread-1",
        run_id="run-1",
        call_id="call-1",
        connector_id="mock",
        tool_name="mcp__mock__search_catalog",
        args={"query": "beam"},
    )
    store.record_finished(
        call_id="call-1",
        output={"status": "ok", "result": "found"},
        duration_ms=42,
    )

    rows = store.query(thread_id="thread-1")
    assert len(rows) == 1
    assert rows[0]["status"] == "finished"
    assert rows[0]["duration_ms"] == 42
    assert rows[0]["connector_id"] == "mock"
    assert "beam" in rows[0]["args_summary"]


def test_mcp_audit_store_redacts_error_text(tmp_path: Path):
    store = McpAuditStore(tmp_path / "audit.sqlite")

    store.record_started(
        thread_id="thread-1",
        run_id="run-1",
        call_id="call-1",
        connector_id="mock",
        tool_name="mcp__mock__search_catalog",
        args={"query": "beam"},
    )
    store.record_error(
        call_id="call-1",
        error="request failed with access_token=REAL-SECRET",
        duration_ms=7,
    )

    rows = store.query(thread_id="thread-1")
    assert rows[0]["status"] == "error"
    assert "REAL-SECRET" not in rows[0]["error"]
    assert "***" in rows[0]["error"]


def test_mcp_audit_store_rejects_updates_for_unknown_call_id(tmp_path: Path):
    store = McpAuditStore(tmp_path / "audit.sqlite")

    with pytest.raises(KeyError, match="missing-call"):
        store.record_finished(call_id="missing-call", output={"status": "ok"}, duration_ms=1)
