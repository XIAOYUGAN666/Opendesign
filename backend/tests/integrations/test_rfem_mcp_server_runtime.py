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
    assert "create_steel_i_beam" in mcp.tools
    assert "calculate_all" in mcp.tools
    assert "run_rfem_script" not in mcp.tools
    assert "rfem://status" in mcp.resources
    assert "rfem_modeling_workflow" in mcp.prompts


def test_start_rfem_reports_missing_executable(monkeypatch, tmp_path):
    monkeypatch.setitem(
        __import__("sys").modules,
        "fastmcp",
        SimpleNamespace(FastMCP=FakeMCP),
    )

    from app.integrations.dlubal.rfem_mcp_server.app_factory import create_app
    from app.integrations.dlubal.rfem_mcp_server.tools import lifecycle

    monkeypatch.setattr(lifecycle, "_is_rfem_running", lambda: False)
    mcp = create_app(
        RFEMServerSettings(
            api_key="ak",
            internal_token="token",
            rfem_exe=str(tmp_path / "missing" / "RFEM6.exe"),
        ),
        application_cls=FakeApplication,
    )

    result = mcp.tools["start_rfem"]["fn"]()
    structured = _structured(result)

    assert structured["ok"] is False
    assert structured["error_code"] == "RFEM_EXE_NOT_FOUND"
    assert "RFEM6.exe" in structured["data"]["rfem_exe"]


def test_start_rfem_connects_when_process_is_already_running(monkeypatch):
    monkeypatch.setitem(
        __import__("sys").modules,
        "fastmcp",
        SimpleNamespace(FastMCP=FakeMCP),
    )

    from app.integrations.dlubal.rfem_mcp_server.app_factory import create_app
    from app.integrations.dlubal.rfem_mcp_server.tools import lifecycle

    monkeypatch.setattr(lifecycle, "_is_rfem_running", lambda: True)
    mcp = create_app(
        RFEMServerSettings(
            api_key="ak",
            internal_token="token",
            start_timeout_seconds=1,
            connect_attempt_timeout_seconds=0.5,
        ),
        application_cls=FakeApplication,
    )

    result = mcp.tools["start_rfem"]["fn"]()
    structured = _structured(result)

    assert structured["ok"] is True
    assert structured["data"]["api_connected"] is True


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


def test_build_steel_i_beam_payloads_maps_default_straight_member():
    from app.integrations.dlubal.rfem_mcp_server.tools.modeling import (
        build_steel_i_beam_payloads,
    )

    payloads = build_steel_i_beam_payloads(
        length_m=1.0,
        material_no=1,
        material_name="S235",
        cross_section_no=1,
        cross_section_name="IPE 200",
        start_node_no=1,
        end_node_no=2,
        line_no=1,
        member_no=1,
    )

    assert payloads == [
        ("material", {"no": 1, "name": "S235"}),
        ("cross_section", {"no": 1, "name": "IPE 200", "material": 1}),
        ("node", {"no": 1, "coordinate_1": 0.0, "coordinate_2": 0.0, "coordinate_3": 0.0}),
        ("node", {"no": 2, "coordinate_1": 1.0, "coordinate_2": 0.0, "coordinate_3": 0.0}),
        ("line", {"no": 1, "definition_nodes": [1, 2]}),
        ("member", {"no": 1, "line": 1, "cross_section_start": 1}),
    ]


def test_decode_object_builds_message_before_parse(monkeypatch):
    from app.integrations.dlubal.rfem_mcp_server.rfem import object_codec

    class FakeMessage:
        pass

    def fake_parse(data, message):
        message.data = data

    monkeypatch.setattr(object_codec, "message_class", lambda pathname: FakeMessage)
    monkeypatch.setattr(object_codec, "parse_dict_to_message", fake_parse)

    decoded = object_codec.decode_object({"no": 1}, "node")

    assert isinstance(decoded, FakeMessage)
    assert decoded.data == {"no": 1}


def test_create_nodes_decodes_payload_before_create(monkeypatch):
    from app.integrations.dlubal.rfem_mcp_server.tools import modeling

    app = FakeApplication()
    session = SimpleNamespace(get_active_app=lambda: app)
    lock = RFEMExecutionLock(wait_timeout_seconds=0.1)
    monkeypatch.setattr(
        modeling,
        "decode_object",
        lambda payload, pathname: {"decoded_pathname": pathname, **payload},
    )

    result = modeling._register_create_nodes(
        session,
        lock,
        [{"no": 1, "x": 0.0, "y": 0.0, "z": 0.0}],
    )

    assert _structured(result)["ok"] is True
    assert app.calls == [
        (
            "create_object",
            {
                "decoded_pathname": "node",
                "no": 1,
                "coordinate_1": 0.0,
                "coordinate_2": 0.0,
                "coordinate_3": 0.0,
            },
        )
    ]


def test_create_steel_i_beam_creates_model_and_decoded_objects(monkeypatch):
    from app.integrations.dlubal.rfem_mcp_server.tools import modeling

    mcp = FakeMCP("rfem-test")
    app = FakeApplication()
    session = SimpleNamespace(get_active_app=lambda: app)
    lock = RFEMExecutionLock(wait_timeout_seconds=0.1)
    monkeypatch.setattr(
        modeling,
        "decode_object",
        lambda payload, pathname: {"decoded_pathname": pathname, **payload},
    )
    modeling.register_modeling_tools(mcp, session, lock)

    result = mcp.tools["create_steel_i_beam"]["fn"](
        model_name="beam",
        length_m=1.0,
        material_name="S235",
        cross_section_name="IPE 200",
    )

    assert _structured(result)["ok"] is True
    assert _structured(result)["data"]["created"] == {
        "material": 1,
        "cross_section": 1,
        "nodes": [1, 2],
        "line": 1,
        "member": 1,
    }
    assert app.calls == [
        ("create_model", "beam"),
        ("create_object", {"decoded_pathname": "material", "no": 1, "name": "S235"}),
        (
            "create_object",
            {
                "decoded_pathname": "cross_section",
                "no": 1,
                "name": "IPE 200",
                "material": 1,
            },
        ),
        (
            "create_object",
            {
                "decoded_pathname": "node",
                "no": 1,
                "coordinate_1": 0.0,
                "coordinate_2": 0.0,
                "coordinate_3": 0.0,
            },
        ),
        (
            "create_object",
            {
                "decoded_pathname": "node",
                "no": 2,
                "coordinate_1": 1.0,
                "coordinate_2": 0.0,
                "coordinate_3": 0.0,
            },
        ),
        (
            "create_object",
            {"decoded_pathname": "line", "no": 1, "definition_nodes": [1, 2]},
        ),
        (
            "create_object",
            {
                "decoded_pathname": "member",
                "no": 1,
                "line": 1,
                "cross_section_start": 1,
            },
        ),
    ]


def test_schema_tools_uses_rfem_exe_site_packages(monkeypatch, tmp_path):
    from app.integrations.dlubal.rfem_mcp_server import schema_tools

    rfem_exe = tmp_path / "bin" / "RFEM6.exe"
    rfem_exe.parent.mkdir(parents=True)
    rfem_exe.touch()
    schema_root = rfem_exe.parent / "Lib" / "site-packages" / "dlubal" / "pydantic_schema"
    schema_root.mkdir(parents=True)

    monkeypatch.setenv("RFEM_EXE_PATH", str(rfem_exe))
    monkeypatch.setattr(schema_tools, "_find_dlubal_pydantic_schema_path", lambda: None)

    assert schema_tools.get_dlubal_package_path() == schema_root
