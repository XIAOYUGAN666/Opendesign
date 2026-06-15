from __future__ import annotations

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.modules.connectors.audit import McpAuditStore
from app.modules.connectors.logs import ConnectorLogStore
from app.modules.connectors.secrets import FileSecretStore
from app.modules.connectors.thread_settings import ThreadMcpSettingsStore


def test_thread_settings_round_trip_new_shape(tmp_path):
    store = ThreadMcpSettingsStore(tmp_path / "settings.sqlite")

    saved = store.save(
        "thread-1",
        catalog_revision="rev-1",
        connectors={
            "rfem": {
                "enabled": True,
                "profile": "model_editing",
                "enabled_tools": ["mcp__rfem__get_object"],
                "disabled_tools": ["mcp__rfem__run_rfem_script"],
            }
        },
    )
    loaded = store.get("thread-1")
    missing = store.get("missing-thread")

    assert saved == loaded
    assert loaded.thread_id == "thread-1"
    assert loaded.catalog_revision == "rev-1"
    assert loaded.connectors["rfem"].enabled is True
    assert loaded.connectors["rfem"].profile == "model_editing"
    assert loaded.connectors["rfem"].enabled_tools == ["mcp__rfem__get_object"]
    assert loaded.connectors["rfem"].disabled_tools == ["mcp__rfem__run_rfem_script"]
    assert loaded.updated_at
    assert missing.thread_id == "missing-thread"
    assert missing.catalog_revision == ""
    assert missing.connectors == {}
    assert missing.updated_at == ""


def test_file_secret_store_masks_and_reads_values(tmp_path):
    store = FileSecretStore(tmp_path / "secrets")

    written = store.write_secret("rfem", "dlubal_api_key", "ak-secret")
    status = store.status("rfem", "dlubal_api_key")
    missing = store.status("rfem", "missing")

    assert written["configured"] is True
    assert written["key"] == "dlubal_api_key"
    assert written["masked_value"] != "ak-secret"
    assert written["masked_value"].endswith("cret")
    assert status == written
    assert store.read_secret("rfem", "dlubal_api_key") == "ak-secret"
    assert missing == {"configured": False, "key": "missing"}


def test_file_secret_store_concurrent_writes_are_atomic(tmp_path):
    store = FileSecretStore(tmp_path / "secrets")
    values = [f"ak-secret-{index:03d}" for index in range(80)]

    def write_secret(value: str) -> dict[str, object]:
        return store.write_secret("rfem", "dlubal_api_key", value)

    with ThreadPoolExecutor(max_workers=16) as executor:
        results = list(executor.map(write_secret, values))

    final_value = store.read_secret("rfem", "dlubal_api_key")

    assert all(result["configured"] is True for result in results)
    assert final_value in values


def test_connector_logs_tail_server_and_runtime_logs(tmp_path):
    store = ConnectorLogStore(tmp_path / "logs")

    for index in range(5):
        store.append("rfem", "server", f"server line {index}")
        store.append("rfem", "runtime", f"runtime line {index}")

    logs = store.tail("rfem", lines=2)

    assert logs == {
        "connector_id": "rfem",
        "server_log": ["server line 3", "server line 4"],
        "runtime_log": ["runtime line 3", "runtime line 4"],
    }


def test_audit_store_records_started_finished_and_errors(tmp_path):
    store = McpAuditStore(tmp_path / "audit.sqlite")

    store.record_started(
        thread_id="thread-1",
        run_id="run-1",
        call_id="call-1",
        connector_id="rfem",
        tool_name="get_object",
        canonical_name="mcp__rfem__get_object",
        profile="read_only",
        risk_level="read",
        args={"object_type": "node", "no": 1},
        approval_status="not_required",
    )
    store.record_finished(
        "call-1",
        output={"ok": True, "value": "node"},
        duration_ms=12,
    )
    store.record_started(
        thread_id="thread-1",
        run_id="run-1",
        call_id="call-2",
        connector_id="rfem",
        tool_name="calculate_all",
        canonical_name="mcp__rfem__calculate_all",
        profile="model_editing",
        risk_level="high",
        args={"force": True},
        approval_status="approved",
    )
    store.record_error("call-2", error="boom", duration_ms=34)

    rows = store.query(thread_id="thread-1")

    assert [row["status"] for row in rows] == ["error", "finished"]
    assert rows[0]["call_id"] == "call-2"
    assert rows[0]["error"] == "boom"
    assert rows[0]["duration_ms"] == 34
    assert rows[0]["args_json"] == '{"force": true}'
    assert rows[1]["call_id"] == "call-1"
    assert rows[1]["duration_ms"] == 12
    assert json.loads(rows[1]["output_json"]) == {"ok": True, "value": "node"}


def test_audit_store_redacts_secrets_and_limits_summaries(tmp_path):
    store = McpAuditStore(tmp_path / "audit.sqlite")
    large_output = {
        "ok": True,
        "nested": {
            "client_secret": "client-secret-value",
            "basic_text": "Authorization: Basic BASIC-SECRET",
            "auth_text": "Authorization: Bearer REAL-SECRET",
            "json_text": '{"api_key": "JSON-SECRET", "client_secret": "CLIENT-JSON-SECRET"}',
            "text": "Bearer output-bearer-secret",
        },
        "payload": "x" * 5000,
    }

    store.record_started(
        thread_id="thread-redact",
        run_id="run-1",
        call_id="call-output",
        connector_id="rfem",
        tool_name="get_object",
        canonical_name="mcp__rfem__get_object",
        profile="read_only",
        risk_level="read",
        args={
            "api_key": "plain-api-secret",
            "nested": {
                "access_token": "nested-token-secret",
                "Authorization": "case-secret",
                "safe": "visible",
            },
            "message": (
                "Authorization: Bearer REAL-SECRET "
                "Authorization: Basic BASIC-SECRET "
                "authorization=Bearer EQUALS-SECRET "
                "authorization=Token TOKEN-SECRET "
                '{"api_key": "JSON-SECRET", "client_secret": "CLIENT-JSON-SECRET"} '
                "Bearer bearer-secret token=token-secret"
            ),
        },
        approval_status="not_required",
    )
    store.record_finished("call-output", output=large_output, duration_ms=12)
    store.record_started(
        thread_id="thread-redact",
        run_id="run-1",
        call_id="call-error",
        connector_id="rfem",
        tool_name="calculate_all",
        canonical_name="mcp__rfem__calculate_all",
        profile="model_editing",
        risk_level="high",
        args={"safe": "visible"},
        approval_status="approved",
    )
    store.record_error(
        "call-error",
        error=(
            "RFEM failed Authorization: Bearer REAL-SECRET "
            "Authorization: Basic BASIC-SECRET "
            "authorization=Token TOKEN-SECRET "
            '{"api_key": "JSON-SECRET", "client_secret": "CLIENT-JSON-SECRET"} '
            "authorization: error-secret "
            "Bearer error-bearer-secret api_key=error-api-secret " + ("z" * 5000)
        ),
        duration_ms=34,
    )

    rows = {row["call_id"]: row for row in store.query(thread_id="thread-redact")}
    output_row = rows["call-output"]
    error_row = rows["call-error"]
    combined = "\n".join(
        [
            output_row["args_json"],
            output_row["output_json"],
            error_row["args_json"],
            error_row["error"],
        ]
    )

    for secret in [
        "plain-api-secret",
        "nested-token-secret",
        "case-secret",
        "REAL-SECRET",
        "EQUALS-SECRET",
        "BASIC-SECRET",
        "TOKEN-SECRET",
        "JSON-SECRET",
        "CLIENT-JSON-SECRET",
        "bearer-secret",
        "token-secret",
        "client-secret-value",
        "output-bearer-secret",
        "error-secret",
        "error-bearer-secret",
        "error-api-secret",
    ]:
        assert secret not in combined
    assert "***" in combined
    assert json.loads(output_row["args_json"])["api_key"] == "***"
    output_summary = json.loads(output_row["output_json"])
    assert output_summary["truncated"] is True
    assert len(output_row["output_json"]) < 2500
    assert error_row["error"].startswith("RFEM failed")
    assert len(error_row["error"]) < 2500


def test_audit_store_rejects_blank_call_ids(tmp_path):
    store = McpAuditStore(tmp_path / "audit.sqlite")

    for call_id in (None, "", "   "):
        with pytest.raises(ValueError):
            store.record_started(
                thread_id="thread-1",
                run_id="run-1",
                call_id=call_id,
                connector_id="rfem",
                tool_name="get_object",
                canonical_name="mcp__rfem__get_object",
                profile="read_only",
                risk_level="read",
                args={},
                approval_status="not_required",
            )
        with pytest.raises(ValueError):
            store.record_finished(call_id, output={}, duration_ms=1)
        with pytest.raises(ValueError):
            store.record_error(call_id, error="RFEM failed", duration_ms=1)


def test_audit_store_rejects_duplicate_call_ids_without_overwrite(tmp_path):
    db_path = tmp_path / "audit.sqlite"
    store = McpAuditStore(db_path)

    with sqlite3.connect(db_path) as connection:
        create_sql = connection.execute(
            "SELECT sql FROM sqlite_master WHERE name = 'mcp_tool_audit'",
        ).fetchone()[0]
    assert "call_id TEXT NOT NULL PRIMARY KEY CHECK(length(call_id) > 0)" in create_sql

    store.record_started(
        thread_id="thread-1",
        run_id="run-1",
        call_id="call-dup",
        connector_id="rfem",
        tool_name="get_object",
        canonical_name="mcp__rfem__get_object",
        profile="read_only",
        risk_level="read",
        args={"value": "original"},
        approval_status="not_required",
    )
    with pytest.raises(sqlite3.IntegrityError):
        store.record_started(
            thread_id="thread-1",
            run_id="run-1",
            call_id="call-dup",
            connector_id="rfem",
            tool_name="get_object",
            canonical_name="mcp__rfem__get_object",
            profile="read_only",
            risk_level="read",
            args={"value": "replacement"},
            approval_status="not_required",
        )

    rows = store.query(thread_id="thread-1")

    assert len(rows) == 1
    assert rows[0]["status"] == "started"
    assert rows[0]["args_json"] == '{"value": "original"}'
