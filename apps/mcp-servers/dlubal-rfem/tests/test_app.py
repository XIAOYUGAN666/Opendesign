from __future__ import annotations

import inspect
import importlib.util
import json
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import ANY, MagicMock

import pytest
from fastmcp import Client
from pydantic import SecretStr

import server
from dlubal_rfem_mcp_server import PROVIDER_ID
from dlubal_rfem_mcp_server.app import (
    TOOL_NAMES,
    app_visibility_snapshot,
    create_app,
    mcp,
)
from dlubal_rfem_mcp_server.config import Settings
from dlubal_rfem_mcp_server.history import ToolHistoryStore


OPENAI_TOOL_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")


def make_settings(tmp_path: Path) -> Settings:
    return Settings(
        api_key=SecretStr("secret"),
        history_path=tmp_path / "recent.json",
        history_limit=20,
    )


def make_objects() -> MagicMock:
    objects = MagicMock()
    objects.get_active_model_info.return_value = {"activeModel": "demo.rf6"}
    objects.run_calculation.return_value = {"status": "complete"}
    objects.close_all_models.return_value = {"status": "closed"}
    objects.create_model.return_value = {"status": "created"}
    objects.get_object_list.return_value = []
    objects.get_object_id_list.return_value = [1]
    objects.get_object.return_value = {"no": 1}
    objects.update_object_list.return_value = {"status": "complete"}
    objects.update_object.return_value = {"status": "complete"}
    objects.delete_object_list.return_value = {"status": "complete"}
    objects.delete_object.return_value = {"status": "complete"}
    objects.create_object_list.return_value = {"status": "complete"}
    objects.create_object.return_value = {"status": "complete"}
    return objects


async def list_tools_by_name(app) -> dict[str, object]:
    maybe_tools = app.list_tools()
    tools = await maybe_tools if inspect.isawaitable(maybe_tools) else maybe_tools
    return {tool.name: tool for tool in tools}


def test_tool_names_define_fastmcp_provider_contract() -> None:
    assert TOOL_NAMES == (
        "dlubal_rfem_start_rfem",
        "dlubal_rfem_health_check",
        "dlubal_rfem_get_active_model_info",
        "dlubal_rfem_run_calculation",
        "dlubal_rfem_run_rfem_script",
        "dlubal_rfem_close_all_models",
        "dlubal_rfem_create_model",
        "dlubal_rfem_get_object_list",
        "dlubal_rfem_get_object_id_list",
        "dlubal_rfem_get_object",
        "dlubal_rfem_update_object_list",
        "dlubal_rfem_update_object",
        "dlubal_rfem_delete_object_list",
        "dlubal_rfem_delete_object",
        "dlubal_rfem_create_object_list",
        "dlubal_rfem_create_object",
        "dlubal_rfem_list_dlubal_api_files",
        "dlubal_rfem_get_pydantic_schema",
    )


def test_fastmcp_app_is_named_for_desktop_provider() -> None:
    assert mcp.name == PROVIDER_ID


@pytest.mark.asyncio
async def test_create_app_registers_all_fastmcp_tools(tmp_path: Path) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=SimpleNamespace(is_connected=True),
        history=ToolHistoryStore(tmp_path / "recent.json"),
        catalog=MagicMock(),
        objects=make_objects(),
    )

    tools = await list_tools_by_name(app)
    assert set(tools) == set(TOOL_NAMES)
    assert len(tools) == 18


@pytest.mark.asyncio
async def test_rfem_tools_expose_annotations_and_tags(tmp_path: Path) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=SimpleNamespace(is_connected=True),
        history=ToolHistoryStore(tmp_path / "recent.json"),
        catalog=MagicMock(),
        objects=make_objects(),
    )

    tools = await list_tools_by_name(app)

    for name in TOOL_NAMES:
        assert tools[name].annotations is not None, name
        assert tools[name].tags, name
        assert "rfem" in tools[name].tags

    assert tools["dlubal_rfem_get_active_model_info"].annotations.readOnlyHint is True
    assert tools["dlubal_rfem_get_object"].annotations.readOnlyHint is True
    assert tools["dlubal_rfem_get_pydantic_schema"].annotations.readOnlyHint is True

    assert tools["dlubal_rfem_create_object"].annotations.readOnlyHint is False
    assert tools["dlubal_rfem_create_object"].annotations.destructiveHint is False
    assert tools["dlubal_rfem_update_object"].annotations.destructiveHint is False

    assert tools["dlubal_rfem_delete_object"].annotations.readOnlyHint is False
    assert tools["dlubal_rfem_delete_object"].annotations.destructiveHint is True
    assert tools["dlubal_rfem_close_all_models"].annotations.destructiveHint is True

    assert tools["dlubal_rfem_run_calculation"].annotations.readOnlyHint is False
    assert tools["dlubal_rfem_run_calculation"].annotations.destructiveHint is False
    assert tools["dlubal_rfem_run_rfem_script"].annotations.readOnlyHint is False
    assert tools["dlubal_rfem_run_rfem_script"].annotations.destructiveHint is True


@pytest.mark.asyncio
async def test_rfem_tools_have_visibility_group_tags(tmp_path: Path) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=SimpleNamespace(is_connected=True),
        history=ToolHistoryStore(tmp_path / "recent.json"),
        catalog=MagicMock(),
        objects=make_objects(),
    )

    tools = await list_tools_by_name(app)

    assert {"rfem", "read"}.issubset(tools["dlubal_rfem_get_object"].tags)
    assert {"rfem", "write", "create"}.issubset(
        tools["dlubal_rfem_create_object"].tags
    )
    assert {"rfem", "write", "update"}.issubset(
        tools["dlubal_rfem_update_object"].tags
    )
    assert {"rfem", "destructive", "delete"}.issubset(
        tools["dlubal_rfem_delete_object"].tags
    )
    assert {"rfem", "execute", "calculation"}.issubset(
        tools["dlubal_rfem_run_calculation"].tags
    )
    assert {"rfem", "execute", "script", "destructive"}.issubset(
        tools["dlubal_rfem_run_rfem_script"].tags
    )


@pytest.mark.asyncio
async def test_fastmcp_visibility_disable_and_enable_tool(tmp_path: Path) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=SimpleNamespace(is_connected=True),
        history=ToolHistoryStore(tmp_path / "recent.json"),
        catalog=MagicMock(),
        objects=make_objects(),
    )

    app.disable(names={"dlubal_rfem_run_rfem_script"}, components={"tool"})
    disabled_tools = await list_tools_by_name(app)

    assert "dlubal_rfem_run_rfem_script" not in disabled_tools

    app.enable(names={"dlubal_rfem_run_rfem_script"}, components={"tool"})
    enabled_tools = await list_tools_by_name(app)

    assert "dlubal_rfem_run_rfem_script" in enabled_tools


@pytest.mark.asyncio
async def test_disabled_tool_cannot_be_called(tmp_path: Path) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=SimpleNamespace(is_connected=True),
        history=ToolHistoryStore(tmp_path / "recent.json"),
        catalog=MagicMock(),
        objects=make_objects(),
    )
    app.disable(names={"dlubal_rfem_run_rfem_script"}, components={"tool"})

    async with Client(app) as client:
        result = await client.call_tool(
            "dlubal_rfem_run_rfem_script",
            {"code": "print('blocked')"},
            raise_on_error=False,
        )

    assert result.is_error is True


@pytest.mark.asyncio
async def test_visible_tool_snapshot_marks_visible_tools(tmp_path: Path) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=SimpleNamespace(is_connected=True),
        history=ToolHistoryStore(tmp_path / "recent.json"),
        catalog=MagicMock(),
        objects=make_objects(),
    )
    app.disable(names={"dlubal_rfem_run_rfem_script"}, components={"tool"})

    snapshot = await app_visibility_snapshot(app)
    tool_names = {tool["name"] for tool in snapshot["tools"]}

    assert snapshot["serverId"] == PROVIDER_ID
    assert "dlubal_rfem_health_check" in tool_names
    assert "dlubal_rfem_run_rfem_script" not in tool_names
    assert all(tool["key"] == "tool:" + tool["name"] for tool in snapshot["tools"])


@pytest.mark.asyncio
async def test_create_app_defers_dlubal_schema_import_until_schema_tool_use(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_default_schema_root() -> Path:
        raise ModuleNotFoundError("dlubal.pydantic_schema")

    monkeypatch.setattr(
        "dlubal_rfem_mcp_server.schema_catalog.default_schema_root",
        fail_default_schema_root,
    )

    app = create_app(
        make_settings(tmp_path),
        session=SimpleNamespace(is_connected=True),
        history=ToolHistoryStore(tmp_path / "recent.json"),
        objects=make_objects(),
    )

    tools = await list_tools_by_name(app)
    assert set(tools) == set(TOOL_NAMES)


@pytest.mark.asyncio
async def test_schema_tools_read_installed_dlubal_pydantic_schema(
    tmp_path: Path,
) -> None:
    if importlib.util.find_spec("dlubal.pydantic_schema") is None:
        pytest.skip("dlubal.pydantic_schema is installed from RFEM 6.14")

    app = create_app(
        make_settings(tmp_path),
        session=SimpleNamespace(is_connected=True),
        history=ToolHistoryStore(tmp_path / "recent.json"),
        objects=make_objects(),
    )

    async with Client(app) as client:
        files_result = await client.call_tool("dlubal_rfem_list_dlubal_api_files", {})
        schema_result = await client.call_tool(
            "dlubal_rfem_get_pydantic_schema", {"path_list": ["Node"]}
        )

    files = files_result.data
    schema = schema_result.data
    assert "rfem/structure_core/node_p2p.py" in files
    assert schema["title"] == "Node"


def test_server_tool_names_are_openai_function_compatible() -> None:
    assert all(OPENAI_TOOL_NAME_PATTERN.fullmatch(name) for name in TOOL_NAMES)


@pytest.mark.asyncio
async def test_tool_call_delegates_and_records_redacted_history(tmp_path: Path) -> None:
    objects = make_objects()
    history_path = tmp_path / "recent.json"
    app = create_app(
        make_settings(tmp_path),
        session=SimpleNamespace(is_connected=True),
        history=ToolHistoryStore(history_path),
        catalog=MagicMock(),
        objects=objects,
    )

    async with Client(app) as client:
        await client.call_tool(
            "dlubal_rfem_create_model", {"model_name": "sensitive-model-name"}
        )

    objects.create_model.assert_called_once_with("sensitive-model-name")
    payload = history_path.read_text(encoding="utf-8")
    records = json.loads(payload)
    assert records[0]["toolName"] == "dlubal_rfem_create_model"
    assert records[0]["risk"] == "write"
    assert records[0]["status"] == "complete"
    assert "sensitive-model-name" not in payload


@pytest.mark.asyncio
async def test_run_script_uses_session_and_script_executor(tmp_path: Path) -> None:
    active_app = object()
    session = SimpleNamespace(is_connected=True, get_active_app=lambda: active_app)
    script_executor = MagicMock(return_value="Output:\nok\n")
    app = create_app(
        make_settings(tmp_path),
        session=session,
        history=ToolHistoryStore(tmp_path / "recent.json"),
        catalog=MagicMock(),
        objects=make_objects(),
        script_executor=script_executor,
        rfem_module=object(),
    )

    async with Client(app) as client:
        await client.call_tool(
            "dlubal_rfem_run_rfem_script", {"code": "print('secret-script')"}
        )

    script_executor.assert_called_once_with(
        "print('secret-script')", app=active_app, rfem_module=ANY
    )
    assert "secret-script" not in (tmp_path / "recent.json").read_text(
        encoding="utf-8"
    )


def test_server_main_runs_package_mcp_without_loading_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, object]] = []
    monkeypatch.setenv("PORT", "9876")
    monkeypatch.setattr(
        server,
        "mcp",
        SimpleNamespace(run=lambda **kwargs: calls.append(kwargs)),
    )

    server.main()

    assert calls == [
        {
            "transport": "http",
            "host": "127.0.0.1",
            "port": 9876,
            "path": "/mcp",
        }
    ]
