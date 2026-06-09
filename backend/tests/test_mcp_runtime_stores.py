from __future__ import annotations

import json

from app.mcp_runtime.audit import McpAuditStore
from app.mcp_runtime.logs import ConnectorLogStore
from app.mcp_runtime.secrets import FileSecretStore
from app.mcp_runtime.thread_settings import ThreadMcpSettingsStore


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
