from __future__ import annotations

import pytest

from app.integrations.dlubal.rfem_mcp_server.responses import error_result, success_result
from app.integrations.dlubal.rfem_mcp_server.rfem.locking import RFEMExecutionLock
from app.integrations.dlubal.rfem_mcp_server.settings import RFEMServerSettings


def _structured(result):
    return getattr(result, "structured_content", None) or getattr(
        result,
        "structuredContent",
        None,
    )


def test_success_and_error_tool_results_are_structured():
    ok = success_result("health_check", "RFEM ready", data={"ready": True})
    error = error_result(
        "create_nodes",
        "RFEM 当前忙碌。",
        code="RFEM_BUSY",
        detail="Could not acquire lock.",
    )

    assert "RFEM ready" in str(ok.content)
    assert _structured(ok)["ok"] is True
    assert _structured(ok)["data"] == {"ready": True}
    assert _structured(error)["ok"] is False
    assert _structured(error)["error_code"] == "RFEM_BUSY"


def test_rfem_execution_lock_times_out_when_busy():
    lock = RFEMExecutionLock(wait_timeout_seconds=0.05)
    release = lock.acquire("first")
    try:
        with pytest.raises(TimeoutError, match="RFEM_BUSY"):
            lock.acquire("second")
    finally:
        release()


def test_settings_load_api_key_and_internal_token_from_environment(monkeypatch):
    monkeypatch.setenv("RFEM_API_KEY", "ak-env")
    monkeypatch.setenv("RFEM_MCP_INTERNAL_TOKEN", "token-env")

    settings = RFEMServerSettings.from_env()

    assert settings.api_key == "ak-env"
    assert settings.internal_token == "token-env"
    assert settings.require_auth is True
