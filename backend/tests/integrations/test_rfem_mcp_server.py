from __future__ import annotations

import importlib
import json
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import pytest
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient


def _backend_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "mcp.example.json").is_file():
            return parent
    raise AssertionError("Could not locate backend root")


class FakeMCP:
    def __init__(self, name: str):
        self.name = name
        self.tools = {}
        self.run_calls = []

    def tool(self, name_or_fn=None, **kwargs):
        def decorate(fn):
            name = kwargs.get("name") or getattr(fn, "__name__")
            self.tools[name] = SimpleNamespace(
                fn=fn,
                annotations=kwargs.get("annotations"),
                description=kwargs.get("description") or "",
            )
            return fn

        if callable(name_or_fn):
            return decorate(name_or_fn)
        return decorate

    async def run_async(self, **kwargs):
        self.run_calls.append(kwargs)


class FakeApplication:
    instances = []

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.calls = []
        FakeApplication.instances.append(self)

    def get_application_info(self):
        return SimpleNamespace(name="RFEM 6.14.0006")

    def create_model(self, name: str):
        self.calls.append(("create_model", name))

    def close_all_models(self, save_changes: bool):
        self.calls.append(("close_all_models", save_changes))

    def get_object_id_list(self, object_type: int):
        self.calls.append(("get_object_id_list", object_type))
        return [1, 2]

    def get_object(self, obj):
        self.calls.append(("get_object", obj.__class__.__name__, getattr(obj, "no", None)))
        return SimpleNamespace(no=getattr(obj, "no", None), name="N1")

    def create_object(self, obj):
        self.calls.append(("create_object", obj.__class__.__name__, getattr(obj, "no", None)))

    def update_object(self, obj):
        self.calls.append(("update_object", obj.__class__.__name__, getattr(obj, "no", None)))

    def delete_object(self, obj):
        self.calls.append(("delete_object", obj.__class__.__name__, getattr(obj, "no", None)))


def _install_fake_fastmcp(monkeypatch):
    monkeypatch.setitem(sys.modules, "fastmcp", SimpleNamespace(FastMCP=FakeMCP))


def test_config_prefers_direct_api_key_and_loads_named_key_from_config(tmp_path):
    from app.integrations.dlubal.rfem_mcp_server.config import (
        RFEMServerSettings,
        load_dlubal_api_key,
    )

    config_dir = tmp_path / "dlubal" / "api"
    config_dir.mkdir(parents=True)
    (config_dir / "config.ini").write_text(
        "[api_keys]\ndefault = ak-default\nproject = ak-project\n",
        encoding="utf-8",
    )

    assert load_dlubal_api_key("ak-direct", "project", config_dir) == "ak-direct"
    assert load_dlubal_api_key(None, "project", config_dir) == "ak-project"

    settings = RFEMServerSettings(
        api_key=None,
        api_key_name="project",
        config_path=config_dir,
    ).with_resolved_api_key()

    assert settings.api_key == "ak-project"


def test_config_uses_dlubal_package_config_ini_as_only_default_path(
    monkeypatch,
    tmp_path,
):
    from app.integrations.dlubal.rfem_mcp_server.config import (
        find_config_ini,
        load_dlubal_api_key,
    )

    package_dir = tmp_path / "venv" / "Lib" / "site-packages" / "dlubal" / "api"
    package_dir.mkdir(parents=True)
    (package_dir / "config.ini").write_text(
        "[api_keys]\ndefault = ak-package\n",
        encoding="utf-8",
    )
    appdata_config = tmp_path / "localapp" / "Dlubal" / "api" / "config.ini"
    appdata_config.parent.mkdir(parents=True)
    appdata_config.write_text(
        "[api_keys]\ndefault = ak-appdata\n",
        encoding="utf-8",
    )

    class FakeSpec:
        submodule_search_locations = [str(package_dir)]

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "localapp"))
    monkeypatch.setattr(
        "app.integrations.dlubal.rfem_mcp_server.config.importlib.util.find_spec",
        lambda name: FakeSpec() if name == "dlubal.api" else None,
    )

    assert find_config_ini(None) == package_dir / "config.ini"
    assert load_dlubal_api_key(None, "default", None) == "ak-package"


def test_config_requires_allowed_client_key_when_mcp_auth_is_enabled():
    from app.integrations.dlubal.rfem_mcp_server.config import RFEMServerSettings

    settings = RFEMServerSettings(api_key="ak-dlubal", require_auth=True)

    with pytest.raises(ValueError, match="allowed client key"):
        settings.validate_auth_settings()


def test_auth_and_rate_limit_middleware_reject_missing_invalid_and_excess_requests():
    from app.integrations.dlubal.rfem_mcp_server.auth import APIKeyAuthMiddleware
    from app.integrations.dlubal.rfem_mcp_server.rate_limit import RateLimitMiddleware

    async def ok(request):
        return JSONResponse({"api_key": request.state.api_key})

    app = Starlette(
        routes=[Route("/mcp", ok)],
        middleware=[
            Middleware(APIKeyAuthMiddleware, allowed_keys={"client-key"}, require_auth=True),
            Middleware(RateLimitMiddleware, requests_per_minute=1),
        ],
    )
    client = TestClient(app)

    assert client.get("/mcp").status_code == 401
    assert client.get("/mcp", headers={"Authorization": "Bearer bad"}).status_code == 403

    first = client.get("/mcp", headers={"Authorization": "Bearer client-key"})
    second = client.get("/mcp", headers={"Authorization": "Bearer client-key"})

    assert first.status_code == 200
    assert first.json() == {"api_key": "client-key"}
    assert second.status_code == 429


def test_schema_tools_resolve_schema_and_parse_fake_dlubal_modules(tmp_path, monkeypatch):
    from app.integrations.dlubal.rfem_mcp_server import schema_tools

    schema_root = tmp_path / "pydantic_schema"
    module_dir = schema_root / "rfem" / "structure_core"
    module_dir.mkdir(parents=True)
    (module_dir / "node_p2p.py").write_text("# fake schema marker\n", encoding="utf-8")

    class NodeSchema:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def model_dump(self, exclude_none: bool = True):
            return {k: v for k, v in self.kwargs.items() if not exclude_none or v is not None}

        @classmethod
        def model_json_schema(cls):
            return {"title": "Node", "properties": {"no": {"type": "integer"}}}

    class NodeMessage:
        def __init__(self, no=None, **kwargs):
            self.no = no
            for key, value in kwargs.items():
                setattr(self, key, value)

    pydantic_module = types.ModuleType("dlubal.pydantic_schema.rfem.structure_core.node_p2p")
    pydantic_module.Node = NodeSchema
    api_module = types.ModuleType("dlubal.api.rfem.structure_core.node_pb2")
    api_module.Node = NodeMessage

    monkeypatch.setitem(sys.modules, pydantic_module.__name__, pydantic_module)
    monkeypatch.setitem(sys.modules, api_module.__name__, api_module)
    monkeypatch.setattr(
        schema_tools,
        "parse_dict_to_message",
        lambda data, message: vars(message).update(data),
    )

    assert schema_tools.resolve_module_path("node", root_path=schema_root) == (
        "rfem/structure_core/node_p2p.py"
    )
    assert schema_tools.load_pydantic_schema("node", root_path=schema_root)["title"] == "Node"

    message, schema = schema_tools.pull_dependencies("node", root_path=schema_root)
    filled = schema(no=5, comment=None)
    schema_tools.parse_dict_to_message(filled.model_dump(exclude_none=True), message)

    assert isinstance(message, NodeMessage)
    assert message.no == 5


def test_schema_tools_does_not_call_getcwd_when_schema_package_is_missing(monkeypatch):
    from app.integrations.dlubal.rfem_mcp_server import schema_tools

    fake_os = SimpleNamespace(
        getcwd=lambda: (_ for _ in ()).throw(
            AssertionError("os.getcwd must not be called")
        )
    )
    monkeypatch.setattr(
        schema_tools.importlib.util,
        "find_spec",
        lambda name: None if name == "dlubal.pydantic_schema" else None,
    )
    monkeypatch.setattr(schema_tools, "os", fake_os, raising=False)

    assert str(schema_tools.get_dlubal_package_path()).endswith("dlubal\\pydantic_schema")


def test_create_app_registers_structured_rfem_tools_with_risk_annotations(monkeypatch):
    _install_fake_fastmcp(monkeypatch)

    from app.integrations.dlubal.rfem_mcp_server.config import RFEMServerSettings
    from app.integrations.dlubal.rfem_mcp_server.server import create_app

    FakeApplication.instances.clear()
    settings = RFEMServerSettings(api_key="ak-dlubal", enable_script_tool=False)
    mcp = create_app(settings=settings, application_cls=FakeApplication)

    assert "run_rfem_script" not in mcp.tools
    assert mcp.tools["list_dlubal_api_files"].annotations["readOnlyHint"] is True
    assert mcp.tools["get_pydantic_schema"].annotations["readOnlyHint"] is True
    assert mcp.tools["get_object"].annotations["readOnlyHint"] is True
    assert mcp.tools["create_object"].annotations["destructiveHint"] is True
    assert mcp.tools["update_object"].annotations["destructiveHint"] is True
    assert mcp.tools["delete_object"].annotations["destructiveHint"] is True

    result = mcp.tools["create_model"].fn("beam model")

    assert result == "Model beam model was created"
    assert FakeApplication.instances[-1].calls == [("create_model", "beam model")]


def test_script_tool_is_opt_in_and_rejects_dangerous_python(monkeypatch):
    _install_fake_fastmcp(monkeypatch)

    from app.integrations.dlubal.rfem_mcp_server.config import RFEMServerSettings
    from app.integrations.dlubal.rfem_mcp_server.server import create_app

    disabled = create_app(
        settings=RFEMServerSettings(api_key="ak-dlubal", enable_script_tool=False),
        application_cls=FakeApplication,
    )
    enabled = create_app(
        settings=RFEMServerSettings(api_key="ak-dlubal", enable_script_tool=True),
        application_cls=FakeApplication,
    )

    assert "run_rfem_script" not in disabled.tools
    assert enabled.tools["run_rfem_script"].annotations["destructiveHint"] is True
    assert "executes Python code" in enabled.tools["run_rfem_script"].description
    assert enabled.tools["run_rfem_script"].fn("import os").startswith("Import statements")
    assert "not allowed" in enabled.tools["run_rfem_script"].fn("open('x.txt')")


def test_main_passes_security_middleware_to_fastmcp_run(monkeypatch):
    _install_fake_fastmcp(monkeypatch)

    from app.integrations.dlubal.rfem_mcp_server.config import RFEMServerSettings
    from app.integrations.dlubal.rfem_mcp_server.main import run_server

    async def exercise():
        settings = RFEMServerSettings(
            api_key="ak-dlubal",
            require_auth=True,
            allowed_client_keys=("client-key",),
            rate_limit_rpm=5,
        )
        return await run_server(settings=settings, application_cls=FakeApplication)

    mcp = importlib.import_module("asyncio").run(exercise())

    call = mcp.run_calls[-1]
    assert call["transport"] == "streamable-http"
    assert call["host"] == "127.0.0.1"
    assert call["path"] == "/mcp"
    assert len(call["middleware"]) == 2


def test_mcp_example_includes_disabled_rfem_server_config():
    example = json.loads((_backend_root() / "mcp.example.json").read_text())

    rfem = example["mcpServers"]["rfem"]

    assert rfem == {
        "url": "http://127.0.0.1:8000/mcp",
        "transport": "http",
        "enabled": False,
        "timeout_seconds": 60,
    }
