from __future__ import annotations

from types import SimpleNamespace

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


def test_resolve_object_type_enum_accepts_friendly_names():
    from app.integrations.dlubal.rfem_mcp_server.tools.objects import (
        resolve_object_type_enum,
    )

    assert resolve_object_type_enum(object_type="node") == 24
    assert resolve_object_type_enum(object_type_enum="OBJECT_TYPE_MEMBER") == 27
    assert resolve_object_type_enum(type_name="cross-section") == 22
    assert resolve_object_type_enum(object_type=21) == 21


def test_settings_load_api_key_and_internal_token_from_environment(monkeypatch):
    monkeypatch.setenv("RFEM_API_KEY", "ak-env")
    monkeypatch.setenv("RFEM_MCP_INTERNAL_TOKEN", "token-env")

    settings = RFEMServerSettings.from_env()

    assert settings.api_key == "ak-env"
    assert settings.internal_token == "token-env"
    assert settings.require_auth is True


class FakeMCP:
    def __init__(self, name: str):
        self.name = name
        self.tools = {}
        self.resources = {}
        self.prompts = {}

    def tool(self, name_or_fn=None, **kwargs):
        def decorate(fn):
            self.tools[kwargs.get("name") or fn.__name__] = {"fn": fn, **kwargs}
            return fn

        return decorate(name_or_fn) if callable(name_or_fn) else decorate

    def resource(self, uri: str, **kwargs):
        def decorate(fn):
            self.resources[uri] = {"fn": fn, **kwargs}
            return fn

        return decorate

    def prompt(self, name_or_fn=None, **kwargs):
        def decorate(fn):
            self.prompts[kwargs.get("name") or fn.__name__] = {"fn": fn, **kwargs}
            return fn

        return decorate(name_or_fn) if callable(name_or_fn) else decorate


class FakeApplication:
    def __init__(self, **kwargs):
        self.calls = []

    def get_application_info(self):
        return {"name": "RFEM 6"}

    def create_model(self, name):
        self.calls.append(("create_model", name))

    def create_object(self, obj):
        self.calls.append(("create_object", obj))

    def plausibility_check(self):
        self.calls.append(("plausibility_check",))
        return "ok"


def test_create_app_registers_tools_resources_and_prompts(monkeypatch):
    monkeypatch.setitem(
        __import__("sys").modules,
        "fastmcp",
        SimpleNamespace(FastMCP=FakeMCP),
    )

    from app.integrations.dlubal.rfem_mcp_server.app_factory import create_app

    mcp = create_app(
        RFEMServerSettings(api_key="ak", internal_token="token"),
        application_cls=FakeApplication,
    )

    assert "health_check" in mcp.tools
    assert "create_nodes" in mcp.tools
    assert "calculate_all" in mcp.tools
    assert "run_rfem_script" not in mcp.tools
    assert "rfem://status" in mcp.resources
    assert "rfem_modeling_workflow" in mcp.prompts


def test_create_nodes_maps_friendly_fields(monkeypatch):
    from app.integrations.dlubal.rfem_mcp_server.tools.modeling import build_node_payloads

    payloads = build_node_payloads(
        [
            {
                "no": 1,
                "x": 0.0,
                "y": 2.0,
                "z": 3.0,
                "raw_overrides": {"comment": "start"},
            }
        ]
    )

    assert payloads == [
        {
            "no": 1,
            "coordinate_1": 0.0,
            "coordinate_2": 2.0,
            "coordinate_3": 3.0,
            "comment": "start",
        }
    ]
